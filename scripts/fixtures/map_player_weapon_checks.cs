using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using Spine.Unity;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapPlayerWeaponViews;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

public sealed class MapWeaponSkeletonProbe : MonoBehaviour, IProfessionWeaponSkeleton, ISkeletonComponent
{
    public Spine.Skeleton Native = new Spine.Skeleton(new Spine.SkeletonData());
    public string Animation;
    public Component Component => this;
    public string SkinName => "100";
    public SkeletonDataAsset SkeletonDataAsset => null;
    Spine.Skeleton ISkeletonComponent.Skeleton => Native;
    IProfessionAppearanceSkeleton IProfessionAppearanceSkeletonComponent.Skeleton => throw new InvalidOperationException("Unused appearance assembly in following fixture");
    public void SetSkin(string name) => throw new InvalidOperationException("Unused skin replacement in following fixture");
    public void PlayAnimation(string name, bool loop)
    { if (!loop) throw new InvalidOperationException("Original direction animation must loop"); Animation=name; }
}
public static class MapPlayerWeaponChecks
{
    static void Need(bool value,string message) { if (!value) throw new InvalidOperationException("Original map weapon: "+message); }
    static object Get(object owner,string name) => owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    static void Invoke(object owner,string name) => owner.GetType().GetMethod(name,BindingFlags.Instance|BindingFlags.NonPublic).Invoke(owner,null);
    static int Receivers(MyTransform target) => ((Delegate)typeof(MyTransform).GetField("OnScaleUpdated",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(target))?.GetInvocationList().Length??0;
    public static IEnumerator Verify()
    {
        var targetObject=new GameObject("Isolated original weapon scale target");targetObject.AddComponent<MyEntity>();
        var target=targetObject.AddComponent<MyTransform>();
        var fadeObject=new GameObject("Isolated original skeleton alpha");var fade=fadeObject.AddComponent<SkeletonRendererFade>();
        fade.SetAlpha(0);Need(!fadeObject.activeSelf,"zero alpha deactivates without a skeleton");
        var skeletonObject=new GameObject("Native Spine alpha endpoint");var skeleton=skeletonObject.AddComponent<MapWeaponSkeletonProbe>();
        skeleton.transform.localScale=new Vector3(2,3,4);fade.SetSkeletonRenderer(skeleton);
        Need(skeleton.Native.A==0,"binding a new skeleton applies the last alpha immediately");
        fade.SetAlpha(.4f);Need(fadeObject.activeSelf&&Mathf.Approximately(skeleton.Native.A,.4f),"positive alpha updates actual Spine skeleton and activates");
        var weaponObject=new GameObject("Isolated original following weapon");weaponObject.SetActive(false);
        weaponObject.transform.localPosition=new Vector3(2,3,4);
        var weapon=weaponObject.AddComponent<FollowPlayerWeapon>();weapon.FollowTarget=target;weapon.SkeletonRendererFade=fade;
        weapon.WeaponSkeleton=skeleton;weapon.ConfigureWeapon(new Bindings());weapon.Duration=50;
        weaponObject.SetActive(true);
        Need(Receivers(target)==1 && !(bool)Get(weapon,"mInit"),"Awake subscribes once and defers a profession-less weapon");
        weapon.RefreshAppearance(Sex.Male,(int)Profession.Zhanshi,new AppearanceRuntimeData(Sex.Male));
        Need(skeleton.Animation=="100/loop_R"&&Mathf.Approximately(skeleton.Native.A,.4f),"refresh initializes source direction and rebinds fade");
        Invoke(weapon,"Update");Need(weaponObject.transform.localPosition==new Vector3(2,3,4)&&!(bool)Get(weapon,"mMoving"),"zero-duration source movement snaps to its original right position");
        weaponObject.transform.localPosition=new Vector3(0,3,4);target.Scale=new Vector3(-1,1,1);
        Need(skeleton.transform.localScale==new Vector3(-2,3,4)&&weaponObject.transform.localScale==Vector3.one,"flip actual skeleton transform while retaining weapon transform");
        Need(skeleton.Animation=="100/loop_L"&&Mathf.Approximately((float)Get(weapon,"mMoveDuration"),25),"source left animation and position-dependent interval");
        Need((Vector3)Get(weapon,"mMoveFrom")==new Vector3(-2,3,4)&&(Vector3)Get(weapon,"mMoveTo")==new Vector3(2,3,4),"source movement endpoints are retained even when facing left");
        Invoke(weapon,"Update");Need(weaponObject.transform.localPosition.x>=-2&&weaponObject.transform.localPosition.x<2,"movement begins from source left endpoint");
        target.Scale=Vector3.one;Need(skeleton.transform.localScale.x==2&&skeleton.Animation=="100/loop_R","a second scale event updates skeleton direction");
        skeleton.Native=new Spine.Skeleton(new Spine.SkeletonData());fade.SetSkeletonRenderer(skeleton);
        Need(Mathf.Approximately(skeleton.Native.A,.4f),"skeleton replacement keeps current alpha");
        fade.SetAlpha(-.2f);Need(!fadeObject.activeSelf&&Mathf.Approximately(skeleton.Native.A,-.2f),"source negative alpha is preserved and deactivates");
        Object.Destroy(weaponObject);yield return null;Need(Receivers(target)==0,"destroy releases original scale subscription");
        Object.Destroy(targetObject);Object.Destroy(fadeObject);Object.Destroy(skeletonObject);yield return null;
        Debug.Log("MAP_PLAYER_WEAPON_CHECKS_PASSED");
    }
    sealed class Bindings : IProfessionPlayerWeaponBindings, IProfessionPlayerAppearanceBindings
    {
        public ICharacterPartEntryProvider Parts => throw new InvalidOperationException("No rental in prebound following fixture");
        public IProfessionPlayerAppearanceBindings Player => this;
        public IProfessionPlayerAppearanceSource MainPlayer => throw new InvalidOperationException();
        public AppearanceConfig Config => throw new InvalidOperationException();
        public AppearanceAnimNameCombineRule AnimationRules => throw new InvalidOperationException();
        public bool IsAppearanceValid(object data) => throw new InvalidOperationException();
        public IEnumerable<string> GetSkinNames(object data) => throw new InvalidOperationException();
        public void GetLiteInfo(long id,ProfessionLiteInfoCallback callback,bool force) => throw new InvalidOperationException();
        public void BuildAppearanceRuntimeData(Sex sex,int profession,object data,List<string> append,AppearanceRuntimeData target,IReadOnlyDictionary<SkinType,int> overrides=null) => throw new InvalidOperationException();
        public int GetBaseProfession(int profession) => profession;
        public string GetProfessionIdStr(int profession) => profession==(int)Profession.Zhanshi?"100":"200";
    }
}
