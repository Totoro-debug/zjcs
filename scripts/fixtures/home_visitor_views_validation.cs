using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeVisitorViews;
using Object = UnityEngine.Object;

public static class HomeVisitorViewsValidation
{
    const string Key = "Zjcs.HomeVisitorViewsValidation";
    static int checks, errors;
    static bool started;
    static void Need(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static FieldInfo Field(Type type, string name) {
        while (type != null) { var f=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic); if (f != null) return f; type=type.BaseType; }
        throw new Exception("Missing visitor field: "+name);
    }
    static void Set(object target, string name, object value) => Field(target.GetType(),name).SetValue(target,value);
    static T Get<T>(object target, string name) => (T)Field(target.GetType(),name).GetValue(target);
    static AssetGuidProxy<T> Proxy<T>(string guid) where T:Object { var p=new AssetGuidProxy<T>(); Set(p,"mAssetGuid",guid); return p; }
    static Transform Child(Transform parent,string name) { var g=new GameObject(name); g.transform.SetParent(parent,false); return g.transform; }

    public static void Run()
    {
        string folder="Assets/Editor/HomeVisitorViewsValidation/Generated"+Guid.NewGuid().ToString("N");
        AssetDatabase.CreateFolder("Assets/Editor/HomeVisitorViewsValidation",folder.Substring(folder.LastIndexOf('/')+1));
        var controller=AnimatorController.CreateAnimatorControllerAtPath(folder+"/visitor.controller");
        controller.AddParameter("walk",AnimatorControllerParameterType.Bool);
        controller.AddParameter("idle",AnimatorControllerParameterType.Bool);
        controller.AddParameter("sit",AnimatorControllerParameterType.Trigger);
        var machine=controller.layers[0].stateMachine;
        machine.AddState("Stand");
        var sit=machine.AddState("Sit"); var transition=machine.AddAnyStateTransition(sit);
        transition.hasExitTime=false; transition.duration=0; transition.AddCondition(AnimatorConditionMode.If,0,"sit");
        var prefab=new GameObject("VisitorViewRuleModel");
        prefab.AddComponent<Animator>().runtimeAnimatorController=controller;
        Child(prefab.transform,"ClickCollider").gameObject.AddComponent<BoxCollider>();
        PrefabUtility.SaveAsPrefabAsset(prefab,folder+"/npc.prefab"); Object.DestroyImmediate(prefab);
        EditorUtility.SetDirty(controller); AssetDatabase.SaveAssetIfDirty(controller);
        SessionState.SetString(Key+".fixture",folder);
        SessionState.SetBool(Key,true); SessionState.SetInt(Key+".result",1);
        SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+180);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        Hook(); EditorApplication.isPlaying=true;
    }

    [InitializeOnLoadMethod] static void Hook()
    {
        if (!SessionState.GetBool(Key,false)) return;
        started=false;
        EditorApplication.update-=Tick; EditorApplication.update+=Tick;
        EditorApplication.playModeStateChanged-=Mode; EditorApplication.playModeStateChanged+=Mode;
    }
    static void Mode(PlayModeStateChange state)
    {
        if (state != PlayModeStateChange.EnteredEditMode || !SessionState.GetBool(Key,false)) return;
        SessionState.SetBool(Key,false); EditorApplication.update-=Tick; EditorApplication.playModeStateChanged-=Mode;
        Application.logMessageReceived-=OnLog; EditorApplication.Exit(SessionState.GetInt(Key+".result",1));
    }
    static void OnLog(string message,string stack,LogType type) { if (type==LogType.Error || type==LogType.Exception || type==LogType.Assert) errors++; }
    static void Tick()
    {
        if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Key+".deadline",0)) { Debug.LogError("Visitor-view checks timed out"); EditorApplication.Exit(1); return; }
        if (started || !EditorApplication.isPlaying || EditorApplication.isCompiling) return;
        started=true; errors=0; Application.logMessageReceived+=OnLog;
        new GameObject("Visitor view checks").AddComponent<Runner>().StartCoroutine(Verify());
    }
    sealed class Runner:MonoBehaviour { }
    static IEnumerator Verify()
    {
        var steps=Steps();
        while (true) {
            object current=null; bool more=false; Exception error=null;
            try { more=steps.MoveNext(); if (more) current=steps.Current; } catch(Exception e) { error=e; }
            if (error != null) { Debug.LogException(error); break; }
            if (!more) {
                if (errors!=0) { Debug.LogError("Unexpected visitor-view diagnostics"); break; }
                Debug.Log("HOME_VISITOR_VIEWS_PASSED: "+checks+" checks; native view lifecycle, input, model replacement, gifts, animator parameters and effect arguments");
                SessionState.SetInt(Key+".result",0); break;
            }
            yield return current;
        }
        (steps as IDisposable)?.Dispose(); EditorApplication.isPlaying=false;
    }

    sealed class Handle<T>:IHomeVisitorAsset<T> where T:Object
    {
        public T Result { get; set; }
        public int Releases;
        public bool Unload;
        public void Release(bool tryUnloadAsset) { Releases++; Unload=tryUnloadAsset; }
    }
    sealed class Subscription:IDisposable { public Action DisposeAction; public void Dispose() { DisposeAction(); } }
    sealed class Services:IHomeVisitorViewServices
    {
        public bool Mine=true;
        public bool InMyHome=>Mine;
        public HomeVisitConfig Config { get; set; }
        public GameObject Prefab,Appear,Disappear;
        public Sprite Gift;
        public Action<GameObject> Click;
        public Action AppearanceCompleted;
        public Component Appearance;
        public long AppearancePlayer;
        public bool AppearanceForce;
        public int Popups,PopupIndex,Unhooks;
        public readonly List<Handle<GameObject>> Models=new List<Handle<GameObject>>();
        public readonly List<Handle<Sprite>> Icons=new List<Handle<Sprite>>();
        public readonly List<string> Loads=new List<string>();
        public readonly List<GameObject[]> Plays=new List<GameObject[]>();
        public IDisposable SubscribeGameObjectClick(Action<GameObject> callback) { Click+=callback; return new Subscription { DisposeAction=()=>{ Click-=callback; Unhooks++; } }; }
        public void PopupReceiveBlessingCard(int index) { Popups++; PopupIndex=index; }
        public HomeVisitorItemInfo GetItemInfo(int item) => item==30 ? null : new HomeVisitorItemInfo { Quality=item==20 ? 5 : 2 };
        public HomeVisitorNpcInfo GetNpcInfo(int npc) { Need(npc==17,"Native model lookup uses the visitor's configured NPC ID"); return new HomeVisitorNpcInfo { BodyType=3,HomeFigureModel="fixture-npc" }; }
        public IHomeVisitorAsset<T> LoadAssetByGuid<T>(string guid) where T:Object {
            Loads.Add(guid);
            if (typeof(T)==typeof(Sprite)) { var h=new Handle<Sprite>{Result=Gift}; Icons.Add(h); return (IHomeVisitorAsset<T>)(object)h; }
            return new Handle<T>{Result=(T)(Object)(guid=="appear" ? Appear : Disappear)};
        }
        public IHomeVisitorAsset<GameObject> LoadPrefab(string path) { Need(path=="fixture-npc","NPC appearance uses the original configuration's prefab path"); var h=new Handle<GameObject>{Result=Prefab}; Models.Add(h); return h; }
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays) { Need(!worldPositionStays,"Native NPC instantiation retains local authored coordinates"); return Object.Instantiate(prefab,parent,worldPositionStays); }
        public void Play(GameObject prefab,GameObject source,GameObject target) { Plays.Add(new[]{prefab,source,target}); }
        public void InitPlayerAppearance(Component appearance,long playerId,bool forceUpdateInfo,Action completed) {
            Appearance=appearance; AppearancePlayer=playerId; AppearanceForce=forceUpdateInfo; AppearanceCompleted=completed;
        }
    }

    static Services MakeServices(GameObject prefab,Sprite icon)
    {
        var config=ScriptableObject.CreateInstance<HomeVisitConfig>();
        var offsets=new Zjcs.Official.ProfessionUI.MonoDictionary<int,Vector3>(); offsets.Add(3,new Vector3(1,2,3));
        var icons=new Zjcs.Official.ProfessionUI.MonoDictionary<int,AssetGuidProxy<Sprite>>(); icons.Add(5,Proxy<Sprite>("gift-high"));
        Set(config,"mNpcGiftOffsetDict",offsets); Set(config,"mGiftIconAssetProxyDict",icons);
        return new Services { Config=config,Prefab=prefab,Gift=icon,Appear=new GameObject("AppearFixture"),Disappear=new GameObject("DisappearFixture") };
    }
    static void Bind(HomeVisitorView view,Services services)
    {
        view.Services=services;
        Set(view,"mMoveSpeed",3f); Set(view,"mWalkAnimParam","walk"); Set(view,"mIdleAnimParam","idle");
        Set(view,"mDirNode",Child(view.transform,"Direction")); Set(view,"mSortingGroup",view.gameObject.AddComponent<SortingGroup>());
        Set(view,"mDefaultSortingOrder",4); Set(view,"mGiftGo",Child(view.transform,"Gift").gameObject);
        Set(view,"mGiftIconRenderer",Get<GameObject>(view,"mGiftGo").AddComponent<SpriteRenderer>());
        Set(view,"mAppearDuration",.6f); Set(view,"mDisappearDuration",.4f);
        Set(view,"mAppearPlayableProxy",Proxy<GameObject>("appear")); Set(view,"mDisappearPlayableProxy",Proxy<GameObject>("disappear"));
    }

    static IEnumerator Steps()
    {
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(SessionState.GetString(Key+".fixture","")+"/npc.prefab");
        var tex=new Texture2D(2,2); var icon=Sprite.Create(tex,new Rect(0,0,2,2),Vector2.zero);
        var s=MakeServices(prefab,icon);
        var parent=new GameObject("Visitor parent"); parent.transform.position=new Vector3(20,10,0);
        var root=new GameObject("NPC visitor"); root.SetActive(false); root.transform.SetParent(parent.transform,false);
        var npc=root.AddComponent<HomeNpcVisitorView>(); Bind(npc,s);
        var slot=Child(root.transform,"ModelSlot"); Child(slot,"OldModel").gameObject.SetActive(false);
        var giftOffset=Child(root.transform,"GiftOffset"); Set(npc,"mSlot",slot); Set(npc,"mGiftTransform",giftOffset);
        var rewards=new Dictionary<int,long>{{10,1},{30,1},{20,1}};
        var data=new HomeNpcVisitorData(7,11,17,new DateTime(2020,1,1),rewards);
        Need(data.Index==7 && data.CardId==11 && data.NpcId==17 && data.VisitorType==HomeVisitorType.Npc && data.AwardDict==rewards,"Visitor data retains original identities and reward ownership");
        npc.Init(data); root.SetActive(true); yield return null;
        Need(slot.childCount==1,"Native NPC replacement destroys inactive old model children");
        var model=slot.GetChild(0).gameObject; var anim=model.GetComponent<Animator>(); var collider=model.GetComponentInChildren<Collider>().gameObject;
        Need(s.Click!=null && npc.Index==7,"Actual Unity Start subscribes input after native initialization");
        Need(giftOffset.localPosition==new Vector3(1,2,3),"NPC gift position uses the original body-type offset");
        Need(s.Config.GetNpcGiftOffset(1)==Vector3.zero && s.Config.GetGiftIconAssetProxy(2)==null,"Missing optional gift settings retain original zero/null defaults");
        Need(s.Loads.Count==1 && s.Loads[0]=="gift-high","Gift icon uses the maximum configured quality, ignoring unknown reward items");
        Need(Get<GameObject>(npc,"mGiftGo").activeSelf && Get<SpriteRenderer>(npc,"mGiftIconRenderer").sprite==icon,"Owned-home gift becomes visible with its loaded icon");
        bool loaded=false; npc.CallWhenLoadComplete(()=>loaded=true); Need(loaded,"Native NPC view completes model loading synchronously");
        npc.SetPos(new Vector3(3,4,0)); Need(npc.Pos==new Vector3(3,4,0) && npc.transform.position!=npc.Pos,"View motion uses local coordinates under a translated owner");
        var dir=Get<Transform>(npc,"mDirNode"); dir.localScale=Vector3.one*3;
        npc.LookAt(new Vector3(2,4,0)); Need(dir.localScale==new Vector3(-1,1,1),"Left-facing restores the original unit scale and X flip");
        npc.LookAt(new Vector3(3,4,0)); Need(dir.localScale==Vector3.one,"Equal X faces right with original unit scale");
        npc.SetSortingOrder(19); Need(root.GetComponent<SortingGroup>().sortingOrder==19,"View applies stand sorting override");
        npc.ResetSortingOrder(); Need(root.GetComponent<SortingGroup>().sortingOrder==4,"View restores its authored default sorting order");
        Need(npc.MoveSpeed==3 && npc.AppearDuration==.6f && npc.DisappearDuration==.4f,"View exposes original movement and effect duration settings");
        npc.SetWalkAnim(); Need(anim.GetBool("walk") && !anim.GetBool("idle"),"Walk animation sets original walk/idle booleans");
        npc.SetIdleAnim(); Need(!anim.GetBool("walk") && anim.GetBool("idle"),"Idle animation reverses original walk/idle booleans");
        npc.SetAnimTrigger(""); npc.SetAnimTrigger("sit"); anim.Update(0);
        Need(anim.GetCurrentAnimatorStateInfo(0).IsName("Sit"),"Authored trigger reaches the actual Animator state machine");
        s.Click(root); Need(s.Popups==0,"Unrelated input target does not open a visitor window");
        s.Mine=false; s.Click(collider); Need(s.Popups==0,"Visitor interaction is gated by the original own-home condition");
        s.Mine=true; s.Click(collider); Need(s.Popups==1 && s.PopupIndex==7,"Matching collider opens the blessing card with the actual visitor index");
        npc.PlayAppearEffect(); Need(!anim.GetBool("walk") && !anim.GetBool("idle"),"Appearance clears both locomotion flags before playing");
        Need(s.Plays.Count==1 && s.Plays[0][0]==s.Appear && s.Plays[0][1]==model && s.Plays[0][2]==null,"Appearance passes the original effect prefab, animator source and null target");
        npc.PlayDisappearEffect(); Need(!collider.activeSelf && s.Plays[1][0]==s.Disappear && s.Plays[1][1]==model,"Disappearance plays the original effect and disables the actual click object");
        var oldModel=s.Models[0]; var oldIcon=s.Icons[0]; s.Mine=false;
        npc.Init(data); yield return null;
        Need(oldModel.Releases==1 && oldModel.Unload && oldIcon.Releases==1 && oldIcon.Unload,"Native NPC reinitialization releases previous model and gift handles");
        Need(slot.childCount==1 && !Get<GameObject>(npc,"mGiftGo").activeSelf,"Replacement keeps one model and hides gifts outside the owner's home");
        var lastModel=s.Models[s.Models.Count-1]; var lastIcon=s.Icons[s.Icons.Count-1];
        Object.Destroy(parent); yield return null;
        Need(s.Unhooks==1 && s.Click==null && lastModel.Releases==1 && lastIcon.Releases==1,"Actual Unity destruction releases native model, icon and input subscription");

        var p=MakeServices(prefab,icon); var playerRoot=new GameObject("Player visitor fixture"); playerRoot.SetActive(false);
        var player=playerRoot.AddComponent<HomePlayerVisitorView>(); Bind(player,p);
        var actor=Child(playerRoot.transform,"Appearance"); var playerAnim=actor.gameObject.AddComponent<Animator>(); playerAnim.runtimeAnimatorController=prefab.GetComponent<Animator>().runtimeAnimatorController;
        Set(player,"mAnimator",playerAnim); Set(player,"mPlayerAppearance",actor); var playerClick=Child(playerRoot.transform,"Click").gameObject; Set(player,"mClickObject",playerClick);
        var self=new HomePlayerVisitorData(9,11,42,new DateTime(2020,1,1),rewards,42);
        var other=new HomePlayerVisitorData(10,11,7,new DateTime(2020,1,1),rewards,42);
        Need(self.IsSelf && !other.IsSelf && other.VisitorType==HomeVisitorType.Player,"Player data compares the actual explicitly supplied host identity");
        player.Init(other); playerRoot.SetActive(true); yield return null;
        int callbacks=0; player.CallWhenLoadComplete(()=>callbacks++);
        Need(callbacks==0 && !Get<GameObject>(player,"mGiftGo").activeSelf,"Player visitor waits for appearance loading before showing its gift");
        Need(p.Appearance==actor && p.AppearancePlayer==7 && !p.AppearanceForce,"Player appearance receives original player ID and force-update flag");
        p.AppearanceCompleted(); Need(callbacks==1 && Get<GameObject>(player,"mGiftGo").activeSelf,"Appearance completion invokes the pending callback and then shows the gift");
        player.CallWhenLoadComplete(()=>callbacks++); Need(callbacks==2,"Already-loaded player view invokes callbacks immediately");
        p.Click(playerClick); Need(p.Popups==1 && p.PopupIndex==10,"Player input matches its exact configured click object");
        player.PlayDisappearEffect(); Need(!playerClick.activeSelf && p.Plays[0][1]==actor.gameObject,"Player disappearance retains its animator source and original click shutdown");
        Object.Destroy(playerRoot); yield return null;
        Need(p.Unhooks==1 && p.Icons[0].Releases==1,"Player destruction cleans input and gift ownership");
        Object.Destroy(s.Config); Object.Destroy(s.Appear); Object.Destroy(s.Disappear);
        Object.Destroy(p.Config); Object.Destroy(p.Appear); Object.Destroy(p.Disappear); Object.Destroy(icon); Object.Destroy(tex);
    }
}
