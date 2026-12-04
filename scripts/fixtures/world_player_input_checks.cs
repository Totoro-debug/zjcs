using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.WorldPlayerInput;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeWorldPlayerInput;
using PlayerInput = Zjcs.Official.WorldPlayerInput.WorldPlayerInput;
using InputStage = Zjcs.Official.WorldPlayerInput.StageType;
using Object = UnityEngine.Object;

// Satisfy the original RequireComponent interface in this programmatically
// assembled fixture; all values still come from the loaded original EC view.
public sealed class WorldPlayerInputControllerEndpoint : MonoBehaviour,IMyMapController
{
    public IMyMapController View;
    public Vector3 WorldPos=>View.WorldPos;public MoveAgent MoveAgent=>View.MoveAgent;
    public GameObject GameObject=>View.GameObject;public IMapCharacter MapCharacter=>View.MapCharacter;
    public Pos2d GridPos=>View.GridPos;public MyEntity MyEntity=>View.MyEntity;
    public GridMoverComponentData GridMover=>View.GridMover;public ActionAgentComponentData ActionAgentComponent=>View.ActionAgentComponent;
    public MyGridTransform MyGridTransform=>View.MyGridTransform;public MyMapRegionStatus MyMapRegionStatus=>View.MyMapRegionStatus;
    public IMapCharacterIcon MyIcon=>View.MyIcon;
    public MyMapCharacterStatusType GetStatusType()=>View.GetStatusType();
    public void TeamMemberPlayerStatusUpdate()=>View.TeamMemberPlayerStatusUpdate();
    public void SetModelShowOrder(int order)=>View.SetModelShowOrder(order);
    public void StartOnlyClientMove(MyMapCharacterStatusType type)=>View.StartOnlyClientMove(type);
    public void EndOnlyClientMove()=>View.EndOnlyClientMove();
}

public static class WorldPlayerInputChecks
{
    static void Need(bool value,string message) { if (!value) throw new InvalidOperationException("Original player input: "+message); }
    static void Field(object owner,string name,object value)
    {
        for (var t=owner.GetType();t!=null;t=t.BaseType)
        {
            var field=t.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);
            if (field!=null) { field.SetValue(owner,value);return; }
        }
        throw new MissingFieldException(name);
    }
    public static IEnumerator Verify(MainlineSharedWorld world,object player,ECMapCharacterBaseView controller,NativeMapCharacterValidationIcon icon)
    {
        var owner=new GameObject("Isolated actual player input");owner.SetActive(false);
        var entity=owner.AddComponent<MyEntity>();entity.Entity=controller.MyEntity.Entity;
        var character=owner.AddComponent<MyCharacter>();character.Bind();
        var child=new GameObject("Original EC view lookup");child.transform.SetParent(owner.transform,false);child.SetActive(false);
        var driver=child.AddComponent<ECViewDriver>();Field(driver,"mECViews",new List<IECView>{controller});
        owner.AddComponent<WorldPlayerInputControllerEndpoint>().View=controller;
        var input=owner.AddComponent<PlayerInput>();var services=new Services();
        var nativePlayer=new NativeWorldPlayerInputPlayer(world.Assemblies,player);services.Player=nativePlayer;
        var targets=new NativeWorldPlayerInputTargets(world.Assemblies);
        input.PlayerContext=services;input.ActorTargets=targets;input.PlayerLiteInfoManager=services;
        var clicks=new WorldPlayerClickHandlerManager();var blocks=new WorldActorInputBlockManager();
        input.PlayerClickHandlerManager=clicks;input.WorldActorInputBlockManager=blocks;input.MapInput=services;
        owner.SetActive(true);
        Need(ReferenceEquals(input.MyEntity,entity)&&input.PlayerId==731&&input.IsMyself,"Awake resolves the original driver/view and same source target");
        Need(input.ClickOverriden&&input.Priority==WorldEntityInputPriority.Medium&&!input.ClickByGridCheck()&&!input.ConflictWithInput(input),"original priority, collider/grid and conflict policy");
        Need(input.ClickByColliderCheck(),"unblocked real player collider");
        IWorldActorInputBlockManager.BlockCheckDelegate blocked=id=>id==731;
        blocks.RegisterBlockHandler(blocked);blocks.RegisterBlockHandler(blocked);Need(blocks.ShouldBlock(731)&&!input.ClickByColliderCheck(),"duplicate block registration and source player identity");
        blocks.RemoveBlockHandler(blocked);Need(input.ClickByColliderCheck(),"block removal restores input");
        Need(input.GetEntityMenuItemKey()=="cached-original-name"&&services.CachedId==731,"player target falls back to the original lite cache");
        services.HaveName=false;Need(input.GetEntityMenuItemKey()==string.Empty,"missing lite cache returns empty string");services.HaveName=true;
        var me=new GameObject("Inactive player info reference");me.SetActive(false);icon.MeInfoUI=me.AddComponent<PlayerInfoUI>();
        var other=new GameObject("Inactive other info reference");other.SetActive(false);icon.OtherInfoUI=other.AddComponent<PlayerInfoUI>();
        var texture=new Texture2D(2,2);var meSprite=Sprite.Create(texture,new Rect(0,0,1,1),Vector2.zero);var otherSprite=Sprite.Create(texture,new Rect(1,1,1,1),Vector2.zero);
        icon.MeInfoUI.PlayerIconSprite=me.AddComponent<SpriteRenderer>();icon.MeInfoUI.PlayerIconSprite.sprite=meSprite;
        icon.OtherInfoUI.PlayerIconSprite=other.AddComponent<SpriteRenderer>();icon.OtherInfoUI.PlayerIconSprite.sprite=otherSprite;
        Need(input.GetEntitySprite()==meSprite,"self sprite reads the bound original info widget");
        var position=new Pos2d(23,22);
        Field(input,"mIgnoreClick",true);input.OnClick(position,true);Need(services.Events.Count==0,"ignore flag returns before dispatch");Field(input,"mIgnoreClick",false);
        input.enabled=false;input.OnClick(position,true);Need(services.Events.Count==0,"inactive component returns before dispatch");input.enabled=true;
        IWorldPlayerClickHandlerManager.ClickHandleDelegate first=(id,mine)=>{services.Events.Add("handler-first");return false;};
        IWorldPlayerClickHandlerManager.ClickHandleDelegate second=(id,mine)=>{Need(id==731&&mine,"handler source arguments");services.Events.Add("handler-second");return true;};
        clicks.RegisterHandler(first);clicks.RegisterHandler(first);clicks.RegisterHandler(second);input.OnClick(position,true);
        Need(services.Events.SequenceEqual(new[]{"handler-first","handler-second"}),"original registration order, no duplicates and interception before map event");
        clicks.RemoveHandler(first);clicks.RemoveHandler(second);services.Events.Clear();
        input.OnClick(position,true);Need(services.Events.SequenceEqual(new[]{"entity","popup"})&&services.Built==0,"self without games defers snapshot creation until popup initialization");
        Need(ReferenceEquals(services.Entity,entity.Entity)&&services.Pos.X==23&&services.Pos.Y==22&&services.Logic,"original entity click payload");
        services.InitializePanel();Need(services.Panel.Scene==(int)PanelPopupSceneType.Detail&&services.GroupStage==InputStage.Main&&services.Built==1&&ReferenceEquals(services.BuiltPlayer,nativePlayer),"self detail scene, online snapshot and main skill group");
        Need(ReferenceEquals(services.Panel.Info,services.Brief)&&services.GroupPlayer==-1&&services.GroupTarget==-1,"deferred original info identity and skill group arguments");
        var nativeGames=(IDictionary)NativeMap14SharedPrefabs.Get(player,"CurrentGames");
        var nativeGame=Activator.CreateInstance(world.Assemblies.CommonType("PlayerFightData"));
        NativeMap14SharedPrefabs.Set(nativeGame,"GameMapId",81L);Need(!nativeGames.Contains(4767L),"isolated original game key is unused");nativeGames.Add(4767L,nativeGame);
        try
        {
            var projected=nativePlayer.CurrentGames.Single(entry=>entry.Key==4767L).Value;
            Need(projected.GameMapId==81,"read original fight map");NativeMap14SharedPrefabs.Set(nativeGame,"GameMapId",82L);
            Need(projected.GameMapId==82,"project live original fight changes");
            services.Reset();services.Switch=new UniTaskCompletionSource();input.OnClick(position,false);
            Need(services.Events.SequenceEqual(new[]{"entity","switch:4767"}),"actual original game drives self click return");
            services.Switch.TrySetResult();yield return null;Need(services.Popup==null,"actual game return does not open self detail");
        }
        finally { nativeGames.Remove(4767L); }
        services.Reset();var tracking=new Games();tracking.Items.Add(new KeyValuePair<long,IMapPlayerInputFight>(7,new Fight(0)));tracking.Items.Add(new KeyValuePair<long,IMapPlayerInputFight>(8,new Fight(10)));tracking.Items.Add(new KeyValuePair<long,IMapPlayerInputFight>(9,new Fight(11)));
        services.Player=new Player(731,tracking);services.Switch=new UniTaskCompletionSource();input.OnClick(position,false);
        Need(services.Events.SequenceEqual(new[]{"entity","switch:8"})&&tracking.Disposed==0,"skip zero map and suspend on first active game without disposing early");
        services.Switch.TrySetResult();yield return null;
        Need(tracking.Disposed==1&&services.Popup==null&&services.Built==0,"return after first switch and dispose original enumeration");
        services.Reset();services.Player=new Player(732,Array.Empty<KeyValuePair<long,IMapPlayerInputFight>>());
        Need(!input.IsMyself&&input.GetEntitySprite()==otherSprite,"other sprite uses the other original info widget");
        services.Request=new UniTaskCompletionSource<object>();input.OnClick(position,false);
        Need(services.Events.SequenceEqual(new[]{"entity","brief:731"}),"other player publishes map input before waiting for brief");
        owner.SetActive(false);services.Request.TrySetResult(new object());yield return null;
        Need(services.Popup==null,"inactive GameObject suppresses late other-player popup");owner.SetActive(true);
        services.Reset();services.Request=new UniTaskCompletionSource<object>();input.OnClick(position,true);input.enabled=false;
        var brief=new object();services.Request.TrySetResult(brief);yield return null;
        Need(services.Popup!=null,"disabled component on active GameObject retains the original post-await popup behavior");
        services.InitializePanel();Need(ReferenceEquals(services.Panel.Info,brief)&&services.Panel.Scene==(int)PanelPopupSceneType.Map&&services.GroupStage==InputStage.PlayerDuel,"other info identity, map scene and duel group");input.enabled=true;
        services.Reset();services.Request=new UniTaskCompletionSource<object>();input.OnClick(position,false);services.Request.TrySetResult(null);yield return null;Need(services.Popup==null,"null brief suppresses popup");
        var failures=new List<Exception>();Action<Exception> capture=failures.Add;UniTaskScheduler.UnobservedTaskException+=capture;
        try
        {
            services.Reset();services.Request=new UniTaskCompletionSource<object>();input.OnClick(position,false);
            services.Request.TrySetException(new InvalidOperationException("isolated-original-brief-failure"));yield return null;
            Need(failures.Count==1&&failures[0].Message=="isolated-original-brief-failure"&&services.Popup==null,"original UniTaskVoid publishes await failures without opening a panel");
        }
        finally { UniTaskScheduler.UnobservedTaskException-=capture; }
        Need(nativePlayer.Id==(long)NativeMap14SharedPrefabs.Get(player,"Id")&&nativePlayer.CurrentGames.Count()==((IDictionary)NativeMap14SharedPrefabs.Get(player,"CurrentGames")).Count,"live original main-player projection and game enumeration");
        var sharedCharacter=character.Component.Original;var originalTarget=NativeMap14SharedPrefabs.Get(sharedCharacter,"TargetData");
        var npcTarget=Activator.CreateInstance(world.Assemblies.CommonType("NpcTargetData"));NativeMap14SharedPrefabs.Set(npcTarget,"TargetId",8402L);
        try
        {
            NativeMap14SharedPrefabs.Set(sharedCharacter,"TargetData",npcTarget);services.Reset();input.OnClick(position,false);
            Need(services.Events.SequenceEqual(new[]{"entity"})&&services.Popup==null,"non-player target keeps map notification and skips player UI");
        }
        finally { NativeMap14SharedPrefabs.Set(sharedCharacter,"TargetData",originalTarget); }
        Object.Destroy(character);yield return null;services.Reset();input.OnClick(position,false);
        Need(services.Events.Count==0,"missing MyCharacter returns before map notification");
        Object.Destroy(owner);Object.Destroy(me);Object.Destroy(other);Object.Destroy(meSprite);Object.Destroy(otherSprite);Object.Destroy(texture);yield return null;
        Debug.Log("WORLD_PLAYER_INPUT_CHECKS_PASSED");
    }
    sealed class Fight : IMapPlayerInputFight { readonly long map;public Fight(long map){this.map=map;}public long GameMapId=>map; }
    sealed class Player : IMapPlayerInputPlayer
    { public long Id{get;}public IEnumerable<KeyValuePair<long,IMapPlayerInputFight>> CurrentGames{get;}public Player(long id,IEnumerable<KeyValuePair<long,IMapPlayerInputFight>> games){Id=id;CurrentGames=games;} }
    sealed class Games : IEnumerable<KeyValuePair<long,IMapPlayerInputFight>>
    {
        public readonly List<KeyValuePair<long,IMapPlayerInputFight>> Items=new List<KeyValuePair<long,IMapPlayerInputFight>>();public int Disposed;
        public IEnumerator<KeyValuePair<long,IMapPlayerInputFight>> GetEnumerator(){try{foreach(var value in Items)yield return value;}finally{Disposed++;}}
        IEnumerator IEnumerable.GetEnumerator()=>GetEnumerator();
    }
    sealed class Panel : IProfessionPlayerInfoDetailPanel
    { public object Info;public int Scene;public void Init(object info,int scene,int plan){Info=info;Scene=scene;} }
    sealed class Lite : IMapActorInputLiteInfo {public string Name=>"cached-original-name";}
    sealed class Services : IMapPlayerInputContext,IMapPlayerInputMap,IMapActorInputNames
    {
        public IMapPlayerInputPlayer Player;public IMapPlayerInputPlayer MainPlayer=>Player;
        public readonly List<string> Events=new List<string>();public bool HaveName=true;public long CachedId;
        public ECViewEntityData Entity;public Pos2d Pos;public bool Logic;
        public UniTaskCompletionSource<object> Request;public UniTaskCompletionSource Switch;
        public Action<IProfessionPlayerInfoDetailPanel> Popup;public Panel Panel;public int Built;public IMapPlayerInputPlayer BuiltPlayer;public object Brief=new object();
        public InputStage GroupStage;public long GroupPlayer,GroupTarget;
        public bool TryGetLiteInfoFromCache(long id,out IMapActorInputLiteInfo info){CachedId=id;info=HaveName?new Lite():null;return HaveName;}
        public void FireOnClickEntityInput(ECViewEntityData entity,Pos2d pos,bool logic){Events.Add("entity");Entity=entity;Pos=pos;Logic=logic;}
        public void ClickStage(Zjcs.Official.LegacyWorldStages.LegacyWorldStageComponentData stage,Pos2d pos,bool logic)=>throw new InvalidOperationException("Player click does not click stage");
        public UniTask<object> GetPlayerBriefInfo(long id){Events.Add("brief:"+id);return Request.Task;}
        public UniTask SwitchInGame(long id){Events.Add("switch:"+id);return Switch.Task;}
        public object BuildPlayerBriefInfo(IMapPlayerInputPlayer player,bool isOnline){Need(isOnline,"source self brief online flag");Built++;BuiltPlayer=player;return Brief;}
        public int GetSkillGroupId(InputStage stage,long player,long target){GroupStage=stage;GroupPlayer=player;GroupTarget=target;return 42;}
        UniTask IMapPlayerInputContext.Popup(Action<IProfessionPlayerInfoDetailPanel> init){Events.Add("popup");Popup=init;return UniTask.CompletedTask;}
        public void InitializePanel(){Panel=new Panel();Popup(Panel);}
        public void Reset(){Events.Clear();Popup=null;Panel=null;Built=0;}
    }
}
