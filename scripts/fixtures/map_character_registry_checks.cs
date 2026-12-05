using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.MapCharacterRegistry;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.EntityRadar;
using Zjcs.Official.MapCharacterExtenders;
using Zjcs.Offline.World.NativeMapCharacterRegistry;

public static class MapCharacterRegistryChecks
{
    static bool expectingDuplicate;static int duplicateDiagnostics;
    public static bool IsExpectedDiagnostic(string message,LogType type)
    {if(expectingDuplicate&&type==LogType.Error&&message.StartsWith("AddCharacter failed, PlayerId 重复了 :731,")){duplicateDiagnostics++;return true;}return false;}
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original character registry: "+reason);}
    public static void Verify(ECWorldMapCharacterView view,IMapCharacterContext context)
    {
        var first=new MapMyCharacterManager();var second=new MapMyCharacterManager();using var proxy=new MapMyCharacterManagerProxy{Context=context};var trace=new List<string>();
        using var add=proxy.OnMapCharacterAdd.Subscribe((id,c)=>{Need(ReferenceEquals(c,view),"original loaded view identity");trace.Add("add:"+id);});
        using var remove=proxy.OnMapCharacterRemove.Subscribe(id=>trace.Add("remove:"+id));
        using var current=proxy.OnMeMapControllerUpdated.Subscribe((previous,now)=>trace.Add("me:"+(previous==null?"null":"view")+":"+(now==null?"null":"view")));
        Need(proxy.CharacterCount==0&&proxy.MyMeUiCharacter==null&&!proxy.MeMapControllerIniting&&!proxy.ForeachMyUiMapCtrl().Any()&&!proxy.TryGetCharacter(731,out var absent)&&absent==null,"unbound proxy retains original defaults");
        proxy.NotifyMeCharacterIniting(view);proxy.NotifyMeCharacterInited(view);proxy.AddCharacter(731,view);Need(trace.Count==0,"unbound source proxy performs no forwarding");
        proxy.SetMapMyCharacterManager(first);proxy.AddCharacter(0,view);proxy.AddCharacter(-1,view);Need(proxy.CharacterCount==0&&trace.Count==0,"original nonpositive player IDs are ignored");
        proxy.NotifyMeCharacterIniting(view);Need(proxy.MeMapControllerIniting&&proxy.MyMeUiCharacter==null,"original initializing state precedes publication");proxy.NotifyMeCharacterInited(view);
        Need(!proxy.MeMapControllerIniting&&ReferenceEquals(proxy.MyMeUiCharacter,view)&&trace.SequenceEqual(new[]{"me:null:view"}),"actual loaded main controller is published before registration");
        proxy.AddCharacter(731,view);Need(proxy.CharacterCount==1&&proxy.TryGetCharacter(731,out var actual)&&ReferenceEquals(actual,view)&&trace.Last()=="add:731","same actual character is registered");
        Need(proxy.ForeachMyUiMapCtrl().Single().Key==731&&ReferenceEquals(proxy.ForeachMyUiMapCtrl().Single().Value,view),"source dictionary enumeration retains identity");
        int before=trace.Count;duplicateDiagnostics=0;expectingDuplicate=true;try{proxy.AddCharacter(731,view);}finally{expectingDuplicate=false;}
        Need(duplicateDiagnostics==1&&trace.Count==before&&proxy.CharacterCount==1,"duplicate branch reports the original diagnostic without replacing or republishing");
        proxy.NotifyMeCharacterInited(view);Need(trace.Last()=="me:view:view","source repeated main-controller publication remains observable");
        trace.Clear();proxy.RemoveCharacter(731);Need(trace.SequenceEqual(new[]{"me:view:null","remove:731"})&&proxy.CharacterCount==0&&proxy.MyMeUiCharacter==null,"main controller clears before original remove notification");
        proxy.RemoveCharacter(999);Need(trace.Last()=="remove:999","original absent-character removal still notifies");
        trace.Clear();proxy.SetMapMyCharacterManager(second);first.AddCharacter(731,view);first.NotifyMeCharacterInited(view);Need(trace.Count==0&&proxy.CharacterCount==0,"manager replacement detaches all three old subscriptions");
        second.AddCharacter(731,view);second.NotifyMeCharacterInited(view);Need(trace.SequenceEqual(new[]{"add:731","me:null:view"}),"replacement manager forwards original callback order");
        trace.Clear();proxy.SetMapMyCharacterManager(null);second.RemoveCharacter(731);Need(trace.Count==0&&proxy.CharacterCount==0&&proxy.MyMeUiCharacter==null,"null manager removes forwarding and exposes source defaults");
        proxy.SetMapMyCharacterManager(first);proxy.Dispose();first.RemoveCharacter(731);Need(trace.Count==0,"disposed proxy releases event leases");
        proxy.AddCharacter(731,view);Need(first.CharacterCount==1&&proxy.CharacterCount==1&&trace.Count==0,"source disposal retains manager method forwarding while removing event forwarding");
        proxy.SetMapMyCharacterManager(second);second.AddCharacter(731,view);Need(trace.SequenceEqual(new[]{"add:731"}),"source manager assignment after disposal creates fresh subscriptions");
        using(var native=new NativeMapCharacterManagerBindings(proxy))
        {
            var radar=(IRadarCharacterManager)native;var extensions=(IMapCharacterExtendPlayer)native;IRadarCharacterController published=null;int notifications=0;
            Action<IRadarCharacterController,IRadarCharacterController> changed=(beforeController,afterController)=>{if(published!=null)Need(ReferenceEquals(beforeController,published),"radar event retains previous controller identity");published=afterController;notifications++;};
            radar.OnMeMapControllerUpdated+=changed;native.NotifyMeCharacterIniting(view);Need(native.MeMapControllerIniting,"same source initializing state reaches scene services");native.NotifyMeCharacterInited(view);
            Need(notifications==1&&ReferenceEquals(native.MyMeUiCharacter,view)&&ReferenceEquals(extensions.MyMeUiCharacter,view)&&ReferenceEquals(radar.MyMeUiCharacter,published),"all consumers share the one original proxy controller");
            Need(published.MyEntity==view.MyEntity&&published.GridPos==view.GridPos,"radar borrows actual loaded native entity and grid");native.NotifyMeCharacterInited(view);Need(notifications==2&&ReferenceEquals(radar.MyMeUiCharacter,published),"repeated source notifications retain stable radar adapter identity");
            native.RemoveCharacter(731);Need(notifications==3&&published==null&&radar.MyMeUiCharacter==null&&extensions.MyMeUiCharacter==null,"actual source removal clears every consumer together");
            radar.OnMeMapControllerUpdated-=changed;native.NotifyMeCharacterInited(view);Need(notifications==3,"native event removal releases the exact callback");
            radar.OnMeMapControllerUpdated+=changed;native.Dispose();second.NotifyMeCharacterInited(view);Need(notifications==3,"native scope disposal detaches proxy forwarding");
        }
        Debug.Log("MAP_CHARACTER_REGISTRY_SOURCE_PASSED");
    }
}
