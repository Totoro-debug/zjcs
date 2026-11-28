// FILE: HudFixtureState.cs
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleHudUI;
using Object=UnityEngine.Object;
public static class HudFixtureState
{
    public static readonly List<string> Events=new List<string>(),Errors=new List<string>();
    public static void Require(bool value,string message) {if(!value) throw new InvalidOperationException(message);}
    public static void Set(object owner,string name,object value)
    {owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public).SetValue(owner,value);}
    public static FightPanelModuleSlotProxy Slot(Transform slot,string guid=null)
    {
        object proxy=default(FightPanelModuleSlotProxy);Set(proxy,"mSlot",slot);
        if(guid!=null) {var asset=new AssetGuidProxy<GameObject>();Set(asset,"mAssetGuid",guid);Set(proxy,"mAssetGuidProxy",asset);}
        return (FightPanelModuleSlotProxy)proxy;
    }
}
public interface IHudFixtureService:IFightPanelModuleService {string Id {get;}}
public interface IHudFixtureBService:IFightPanelModuleService {string Id {get;}}
public sealed class HudFixtureHost:IBattleHudServices,IBattleHudFightRoot,IBattleHudSettingsConfig,IBattleHudGameData,IBattleHudResourceLoader
{
    public HudFixtureFight FightView;
    public bool Initialized {get;set;}
    public bool HasFightRoot=>FightView!=null;
    public BattleHudFight Fight=>FightView;
    public event Action OnInitialized;
    public int Subscribers=>OnInitialized?.GetInvocationList().Length??0;
    public void Initialize() {Initialized=true;OnInitialized?.Invoke();}
    public IBattleHudFightRoot FightRoot=>this;
    public IBattleHudSettingsConfig Settings=>this;
    public IBattleHudFightSettings Value {get;}=new BattleHudChatSettings(new[]{8});
    public IBattleHudGameData GameData=>this;
    public bool IsGamePlayback {get;set;}
    public long BulletScreenId {get;set;}
    public IReadOnlyCollection<int> OpenBulletScreenStageTypes {get;}=new[]{7};
    public IBattleHudResourceLoader Resources=>this;
    public readonly Dictionary<string,GameObject> Prefabs=new Dictionary<string,GameObject>();
    public readonly List<int> Disposed=new List<int>();
    public int Loads,Injections;
    public void Inject(GameObject instance) {Injections++;}
    public IBattleHudAssetHandle<T> LoadAssetByGuid<T>(string guid) where T:Object
    {return new Handle<T>((T)(Object)Prefabs[guid],++Loads,Disposed);}
    sealed class Handle<T>:IBattleHudAssetHandle<T> where T:Object
    {
        readonly T value;readonly int id;readonly List<int> disposed;bool released;
        public Handle(T value,int id,List<int> disposed) {this.value=value;this.id=id;this.disposed=disposed;}
        public T Result=>!released?value:throw new ObjectDisposedException("native HUD resource handle");
        public void Dispose() {HudFixtureState.Require(!released,"No double resource release");released=true;disposed.Add(id);}
    }
}

// FILE: HudFixtureFight.cs
using UnityEngine;
using Zjcs.Official.BattleHudUI;
public sealed class HudFixtureFight:BattleHudFight,IBattleHudFightComponent,IBattleHudStageInfo
{
    public int StageType=7;
    public override IBattleHudFightComponent Component=>this;
    public IBattleHudStageInfo StageInfo=>this;
    public int Type=>StageType;
}

// FILE: HudFixtureModule.cs
using System;
using UnityEngine;
using Zjcs.Official.BattleHudUI;
public abstract class HudFixtureModule:FightPanelModuleBase
{
    public string Id;
    public bool Desired=true;
    public string ThrowAt;
    public int Evaluations,Applies,Changes;
    public bool ToggleDuringFlush;
    public override EVisibilityOwner VisibilityOwner=>EVisibilityOwner.Panel;
    protected void Observe(string phase)
    {HudFixtureState.Events.Add(Id+"."+phase);if(ThrowAt==phase) throw new InvalidOperationException("fixture "+Id+" "+phase);}
    public override void Init(IFightMainPanelCommonContext panel) {base.Init(panel);Observe("init");}
    public override void OnActivate() {Observe("activate");}
    public override void OnDeactivate() {Observe("deactivate");}
    public override void OnDispose() {Observe("dispose");base.OnDispose();}
    public override bool EvaluateVisible() {Evaluations++;Observe("evaluate");return Desired;}
    public override void ApplyVisible(bool visible) {Applies++;Observe("apply");base.ApplyVisible(visible);}
    public override void OnVisibleChanged(bool visible)
    {Changes++;if(ToggleDuringFlush) {Desired=!visible;Panel.RequestFlushVisibility();}}
    public T Spawn<T>(AssetGuidProxy<GameObject> asset,Transform parent,T existing=null) where T:Component
    {return GetOrInstantiate(asset,parent,existing);}
}

// FILE: HudFixtureModuleA.cs
public sealed class HudFixtureModuleA:HudFixtureModule,IHudFixtureService
{ string IHudFixtureService.Id=>Id; }

// FILE: HudFixtureModuleB.cs
public sealed class HudFixtureModuleB:HudFixtureModule,IHudFixtureBService
{ string IHudFixtureBService.Id=>Id; }

// FILE: HudFixtureSkillModule.cs
using Zjcs.Official.BattleHudUI;
public sealed class HudFixtureSkillModule:HudFixtureModule,IFightMainPanelSkillModule
{
    public bool Visible=>gameObject.activeSelf;
    public object Provider;
    public void SetVisibleIntent(bool visible) {Desired=visible;Panel.RequestFlushVisibility();}
    public void SetDataProvider(object provider) {Provider=provider;}
    public void RefreshSkillPlanClickTip() {}
}

// FILE: HudFixtureChatModule.cs
using Zjcs.Official.BattleHudUI;
public sealed class HudFixtureChatModule:HudFixtureModule,IFightMainPanelChatModule
{ public void EnableChat(bool enable) {Desired=enable;Panel.RequestFlushVisibility();} }

// FILE: HudFixtureSelfModule.cs
using Zjcs.Official.BattleHudUI;
public sealed class HudFixtureSelfModule:HudFixtureModule
{ public override EVisibilityOwner VisibilityOwner=>EVisibilityOwner.Self; }

// FILE: HudFixtureBusiness.cs
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.BattleHudUI;
public sealed class HudFixtureBusiness:MonoBehaviour,IFightPanelBusinessModule
{
    public bool ThrowAll,ThrowConfigs,OverrideConfigs;
    void Observe(string phase)
    {HudFixtureState.Events.Add("Business."+phase);if(ThrowAll) throw new InvalidOperationException("fixture business "+phase);}
    public void Init(IFightMainPanel panel) {Observe("init");}
    public void OnActivate() {Observe("activate");}
    public void OnDeactivate() {Observe("deactivate");}
    public void OnDispose() {Observe("dispose");}
    public IReadOnlyList<CommonMutexConfig> GetCommonModuleMutexConfigs()
    {
        if(ThrowConfigs) throw new InvalidOperationException("fixture business mutex");
        return OverrideConfigs ? Array.Empty<CommonMutexConfig>() : null;
    }
}

// FILE: BattleHudRuntimeValidationRunner.cs
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleHudUI;
using Object=UnityEngine.Object;
public sealed class BattleHudRuntimeValidationRunner:MonoBehaviour
{
    public Action<string> Completed;
    IEnumerator Start()
    {
        Application.logMessageReceived+=Log;
        var routine=Check();string failure=null;
        while(true)
        {
            object next=null;bool more=false;
            try {more=routine.MoveNext();if(more) next=routine.Current;}
            catch(Exception error) {failure=error.ToString();}
            if(failure!=null || !more) break;
            yield return next;
        }
        Application.logMessageReceived-=Log;
        Completed(failure);
    }
    void Log(string message,string stack,LogType type)
    {if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert) HudFixtureState.Errors.Add(message);}
    static void Require(bool value,string detail) {HudFixtureState.Require(value,detail);}
    static T Add<T>(Transform parent,string name) where T:Component
    {var go=new GameObject(name);go.transform.SetParent(parent,false);return go.AddComponent<T>();}
    static int ErrorCount(string fragment)=>HudFixtureState.Errors.Count(e=>e.Contains(fragment));
    IEnumerator Check()
    {
        HudFixtureState.Events.Clear();HudFixtureState.Errors.Clear();
        var scopeRoot=new GameObject("Native HUD module test scope");
        var templates=new GameObject("Native HUD module test prefabs");templates.SetActive(false);
        var host=new HudFixtureHost();host.FightView=Add<HudFixtureFight>(scopeRoot.transform,"Fight view");
        var scope=scopeRoot.AddComponent<BattleHudServiceScope>();scope.Services=host;
        var prefabA=Add<HudFixtureModuleA>(templates.transform,"ModuleA");prefabA.Id="A";
        var prefabB=Add<HudFixtureModuleB>(templates.transform,"ModuleB");prefabB.Id="B";
        prefabB.transform.localPosition=new Vector3(9,8,7);prefabB.transform.localScale=new Vector3(2,3,4);
        host.Prefabs.Add("a",prefabA.gameObject);host.Prefabs.Add("b",prefabB.gameObject);
        var panelRoot=new GameObject("Current FightMainPanel orchestration");panelRoot.SetActive(false);panelRoot.transform.SetParent(scopeRoot.transform,false);
        var animator=panelRoot.AddComponent<Animator>();animator.runtimeAnimatorController=Resources.Load<RuntimeAnimatorController>("CoreAnimator");
        Require(animator.runtimeAnimatorController!=null,"Real Animator controller fixture");
        var panel=panelRoot.AddComponent<FightMainPanel>();
        var sync=panelRoot.AddComponent<FightMainPanelSyncRotateAnimation>();panel.SyncRotateAnimation=sync;
        HudFixtureState.Set(sync,"mSpeed",new Vector3(0,0,30));
        var fixedRotate=new GameObject("Fixed rotation");fixedRotate.transform.SetParent(panelRoot.transform,false);
        HudFixtureState.Set(sync,"mSyncRotateObjects",new List<Transform>{fixedRotate.transform});
        var slotA=new GameObject("SlotA");slotA.transform.SetParent(panelRoot.transform,false);
        var slotB=new GameObject("SlotB");slotB.transform.SetParent(panelRoot.transform,false);
        var existing=Add<HudFixtureModuleB>(slotB.transform,"ExistingB");existing.Id="B";
        var direct=new GameObject("Direct module slot");direct.transform.SetParent(panelRoot.transform,false);
        var skill=Add<HudFixtureSkillModule>(direct.transform,"Skill");skill.Id="Skill";
        var chat=Add<HudFixtureChatModule>(direct.transform,"Chat");chat.Id="Chat";
        var self=Add<HudFixtureSelfModule>(direct.transform,"Self");self.Id="Self";
        var business=Add<HudFixtureBusiness>(panelRoot.transform,"Business");
        HudFixtureState.Set(panel,"mCommonModuleSlotProxies",new List<FightPanelModuleSlotProxy>{
            HudFixtureState.Slot(slotA.transform,"a"),HudFixtureState.Slot(slotB.transform,"b"),
            HudFixtureState.Slot(skill.transform),HudFixtureState.Slot(chat.transform),HudFixtureState.Slot(self.transform),
            HudFixtureState.Slot(slotA.transform,"a"),HudFixtureState.Slot(null,"unused")});
        scope.Bind(panelRoot);int injected=host.Injections;
        panelRoot.SetActive(true);yield return null;yield return null;
        Require(host.Subscribers==2 && host.Loads==0,"Original GameUIBase waits for initialization and subscribes once per view");
        animator.SetFloat("Probe",42);host.Initialize();
        Require(Mathf.Approximately(animator.GetFloat("Probe"),3),"Slot ancestor Animator.Rebind restores defaults after module instantiation");
        string[] ordered={"A.init","B.init","Skill.init","Chat.init","Self.init","A.activate","B.activate","Skill.activate","Chat.activate","Self.activate","Business.init","Business.activate"};
        Require(HudFixtureState.Events.Take(ordered.Length).SequenceEqual(ordered),"Original load/init/activate/business ordering");
        Require(host.Loads==3 && host.Injections==injected+1,"Repeated asset leases, slot-child reuse and module deduplication");
        Require(panel.GetModule<IHudFixtureBService>()==(object)existing,"Existing slot module retains identity");
        var a=panelRoot.GetComponentsInChildren<HudFixtureModuleA>(true).Single();
        Require(panel.GetModule<IHudFixtureService>()==(object)a,"Service interfaces resolve instantiated modules");
        Require(ErrorCount("slot is null")==1,"Invalid slot is logged and skipped before resource load");
        var context=(IFightMainPanel)panel;
        Require(skill.Visible && chat.gameObject.activeSelf && self.Evaluations==0 && self.Applies==0,"Panel-owned and self-owned visibility");
        object provider=new object();panel.GetModule<IFightMainPanelSkillModule>().SetDataProvider(provider);
        Require(ReferenceEquals(skill.Provider,provider),"Opaque skill-provider identity crosses the original service boundary");
        host.BulletScreenId=4;context.RequestFlushVisibility();
        Require(!skill.Visible && !chat.gameObject.activeSelf,"Bullet screen excludes both original target service interfaces");
        host.FightView.StageType=8;context.RequestFlushVisibility();
        Require(skill.Visible && !chat.gameObject.activeSelf,"Bullet-screen stage membership and configured chat-stage exclusion");
        host.FightView.StageType=7;host.BulletScreenId=0;host.IsGamePlayback=true;context.RequestFlushVisibility();
        Require(!skill.Visible && chat.gameObject.activeSelf,"Playback excludes skills without hiding eligible chat");
        business.OverrideConfigs=true;context.RequestFlushVisibility();Require(skill.Visible,"Business-provided empty mutex list overrides defaults");
        business.OverrideConfigs=false;business.ThrowConfigs=true;context.RequestFlushVisibility();
        Require(!skill.Visible && ErrorCount("GetCommonModuleMutexConfigs failed")>0,"Business mutex failure falls back to the original defaults");
        business.ThrowConfigs=false;host.IsGamePlayback=false;
        int changes=a.Changes;a.Desired=!a.gameObject.activeSelf;a.ToggleDuringFlush=true;context.RequestFlushVisibility();
        Require(a.Changes-changes==3 && ErrorCount("flush not converged")==1,"Reentrant visibility flush stops after exactly three rounds");
        a.ToggleDuringFlush=false;a.Desired=true;context.RequestFlushVisibility();
        a.ThrowAt="evaluate";existing.Desired=false;context.RequestFlushVisibility();
        Require(!existing.gameObject.activeSelf && ErrorCount("EvaluateVisible failed")>0,"Evaluation failures preserve later module processing");
        a.ThrowAt="apply";existing.Desired=true;context.RequestFlushVisibility();
        Require(existing.gameObject.activeSelf && ErrorCount("ApplyVisible failed")>0,"Apply failures preserve later module processing");a.ThrowAt=null;
        var invalid=new AssetGuidProxy<GameObject>();
        Require(a.Spawn(invalid,null,existing)==existing,"Existing component wins before asset/parent validation");
        Require(a.Spawn<HudFixtureModuleB>(invalid,a.transform)==null,"Invalid asset identity is rejected");
        HudFixtureState.Set(invalid,"mAssetGuid","b");Require(a.Spawn<HudFixtureModuleB>(invalid,null)==null,"Missing instantiate parent is rejected");
        var spawned=a.Spawn<HudFixtureModuleB>(invalid,a.transform);
        Require(spawned && spawned.gameObject.activeSelf && spawned.transform.localPosition==new Vector3(9,8,7)
            && spawned.transform.localScale==new Vector3(2,3,4),"Original AutoActive instantiation preserves native local transform");
        Require(host.Loads==4,"Module-level resource lease is retained separately");
        var providerObject=new GameObject("Runtime synchronized rotation");providerObject.transform.SetParent(panelRoot.transform,false);
        var rotationProvider=new RotationProvider(providerObject.transform);providerObject.transform.localEulerAngles=new Vector3(0,0,123);
        sync.AddSyncProvider(rotationProvider);yield return null;
        Vector3 accumulated=(Vector3)typeof(FightMainPanelSyncRotateAnimation).GetField("mAccRotateValue",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(sync);
        Require(Mathf.Abs(Mathf.DeltaAngle(providerObject.transform.eulerAngles.z,accumulated.z))<.01f,"New rotation provider receives accumulated rotation from identity");
        sync.RemoveSyncProvider(rotationProvider);float angle=providerObject.transform.eulerAngles.z;yield return null;yield return null;
        Require(Mathf.Abs(Mathf.DeltaAngle(angle,providerObject.transform.eulerAngles.z))<.001f,"Removed rotation provider stops receiving updates");
        HudFixtureState.Events.Clear();panelRoot.SetActive(false);
        string[] teardown={"Business.deactivate","Self.deactivate","Chat.deactivate","Skill.deactivate","B.deactivate","A.deactivate", "Business.dispose","Self.dispose","Chat.dispose","Skill.dispose","B.dispose","A.dispose"};
        Require(HudFixtureState.Events.SequenceEqual(teardown),"Business-before-common and reverse-order deactivation/disposal");
        Require(host.Disposed.SequenceEqual(new[]{4,1,2,3}),"Module resources release before all retained panel leases in acquisition order");
        Require(panel.GetModule<IHudFixtureService>()==null,"Disposed service registry is cleared");
        yield return null;yield return null;
        Require(!a && existing,"Only instantiated module roots are destroyed; existing slot children survive");
        panelRoot.SetActive(true);yield return null;yield return null;
        Require(host.Loads==7 && host.Subscribers==2,"Reactivation reconstructs modules and resource bags without duplicate game-root subscriptions");
        var currentA=panelRoot.GetComponentsInChildren<HudFixtureModuleA>(true).Single();currentA.ThrowAt="deactivate";
        business.ThrowAll=true;panelRoot.SetActive(false);
        Require(ErrorCount("DeactivateCommonModules failed")>0 && ErrorCount("DeactivateBusinessModules failed")>0
            && ErrorCount("DisposeBusinessModules failed")>0,"Independent teardown exception boundaries");
        yield return null;yield return null;
        Require(host.Disposed.Count==7,"Teardown continues to release panel resources after module/business errors");
        Object.Destroy(panelRoot);yield return null;
        Require(host.Subscribers==0,"Game-root event subscriptions release on destruction");
        Require(HudFixtureState.Errors.All(e=>e.StartsWith("[FightMainPanel]")||e.StartsWith("[FightPanelModuleBase]")),"No unexpected runtime errors");
        Object.Destroy(scopeRoot);Object.Destroy(templates);
        Debug.Log("Current battle HUD orchestration passed: exact lifecycle/order, slot reuse, services, mutexes, reentrant flush limit, exception isolation, Animator rebinding, resource release and reactivation.");
    }
    sealed class RotationProvider:ISyncRotateAnimationProvider
    {readonly Transform value;public RotationProvider(Transform value){this.value=value;}public Transform GetSyncObject()=>value;}
}
