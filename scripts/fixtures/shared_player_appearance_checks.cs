using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Linq.Expressions;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14SharedEntities;

public static class SharedPlayerAppearanceChecks
{
    static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Shared player appearance: "+reason);}
    static object Key(IDictionary values,string name)=>Enum.Parse(values.GetType().GetGenericArguments()[0],name);
    public static void Verify(MainlineSharedWorld world,OfflineMainlineSave original,Func<int,IReadOnlyDictionary<int,int>> points)
    {
        // Protocol-only values on a detached isolated player. No game collection,
        // wardrobe transaction, resource substitute or user save is manufactured.
        string untouched=JsonUtility.ToJson(original);var save=JsonUtility.FromJson<OfflineMainlineSave>(untouched);var wardrobe=save.Player.Wardrobe;
        wardrobe.BaseSkins.Add(new OfflineAppearanceSkin{Type=(int)SkinType.eye,Id=1001});wardrobe.BaseSkins.Add(new OfflineAppearanceSkin{Type=(int)SkinType.hair,Id=2001});
        wardrobe.WornSkins.Add(new OfflineAppearanceSkin{Type=(int)SkinType.eye,Id=1002});wardrobe.WornSkins.Add(new OfflineAppearanceSkin{Type=(int)SkinType.body,Id=3001});wardrobe.WornSkins.Add(new OfflineAppearanceSkin{Type=(int)SkinType.pWeapon,Id=4001});
        wardrobe.WornItems.Add(new OfflineAppearanceSkin{Type=(int)SkinType.headDecoration,Id=5001});wardrobe.WornItems.Add(new OfflineAppearanceSkin{Type=(int)SkinType.backDecoration,Id=5002});
        wardrobe.Dyes.Add(new OfflineAppearanceDye{Type=(int)DyeType.Hair,ColorId=7,Hue=13,Saturation=14,Value=15});
        wardrobe.WearTimes.Add(new OfflineAppearanceWearTime{Type=(int)SkinType.headDecoration,UnixSeconds=1700000000});wardrobe.WornTitleId=39600;wardrobe.AppearanceLevel=3;
        string saved=JsonUtility.ToJson(save);save=JsonUtility.FromJson<OfflineMainlineSave>(saved);wardrobe=save.Player.Wardrobe;
        var player=MainlineSharedPlayerProjection.Create(world,save,732,points);var wrap=Get(player,"AppearanceData");var raw=Get(wrap,"RawData");
        var skins=(IDictionary)Get(raw,"SkinMap");Need(skins.Count==2&&(int)Get(skins[Key(skins,"eye")],"SkinId")==1002&&(int)Get(skins[Key(skins,"hair")],"SkinId")==2001,"save restoration includes base skin, worn override and original SkinData");
        var equip=(IDictionary)Get(raw,"EquipSkinDict");Need(equip.Count==2&&(int)equip[Key(equip,"Clothes")]==3001&&(int)equip[Key(equip,"Weapon")]==4001,"body and weapon use original equipment protocol positions");
        var append=(IDictionary)Get(raw,"AppendAppearanceDict");Need(append.Count==2&&(int)append[Key(append,"headDecoration")]==5001&&(int)append[Key(append,"backDecoration")]==5002,"all worn append items retained");
        var dyes=(IDictionary)Get(raw,"DyeMap");var dye=dyes[Key(dyes,"Hair")];var hsv=Get(dye,"Hsv");Need((int)Get(dye,"ColorId")==7&&(int)Get(hsv,"H")==13&&(int)Get(hsv,"S")==14&&(int)Get(hsv,"V")==15,"original dye and HSV ABI");
        var titles=(IDictionary)Get(raw,"HonorItemDict");Need(titles.Count==1&&(int)titles[Key(titles,"Title")]==39600,"saved title reaches actual shared player appearance");
        var times=(IDictionary)Get(raw,"AppendAppearanceWearTimeDict");Need(times.Count==1&&(DateTime)times[Key(times,"headDecoration")]==DateTimeOffset.FromUnixTimeSeconds(1700000000).UtcDateTime,"recorded wear time remains UTC");
        Need((int)Get(raw,"AppearanceLevel")==3&&(long)Get(raw,"ModifyTimeStamp")==0&&(int)Get(raw,"FullBodyAppearanceId")==0&&((ICollection<int>)Get(raw,"LimitItemExpSet")).Count==0,"saved level and unsynthesized protocol defaults");
        // Force the original lazy wrappers before a second detached restore.
        var skinWrap=Get(wrap,"SkinMap");var titleWrap=Get(wrap,"HonorItemDict");int events=0;var notification=player.GetType().GetEvent("OnAppearanceSkinChanged");var argument=Expression.Parameter(notification.EventHandlerType.GetMethod("Invoke").GetParameters()[0].ParameterType);Action changed=()=>events++;var callback=Expression.Lambda(notification.EventHandlerType,Expression.Invoke(Expression.Constant(changed)),argument).Compile();notification.AddEventHandler(player,callback);
        wardrobe.WornTitleId=0;wardrobe.WornSkins.Single(s=>s.Type==(int)SkinType.eye).Id=1003;MainlineSharedAppearanceProjection.Restore(world.Assemblies,player,wardrobe);
        Need(ReferenceEquals(Get(wrap,"SkinMap"),skinWrap)&&ReferenceEquals(Get(wrap,"HonorItemDict"),titleWrap)&&ReferenceEquals(Get(raw,"SkinMap"),skins)&&titles.Count==0,"original lazy wrappers retain dictionary identity; no stale title");
        Need((int)Get(skins[Key(skins,"eye")],"SkinId")==1003&&events==0,"detached restore updates original raw values without emitting a live appearance transaction");notification.RemoveEventHandler(player,callback);
        Need(JsonUtility.ToJson(original)==untouched&&JsonUtility.ToJson(JsonUtility.FromJson<OfflineMainlineSave>(saved))==saved,"source save stays untouched and protocol fixture roundtrips");
        Debug.Log("SHARED_PLAYER_APPEARANCE_RESTORE_PASSED");
    }
}
