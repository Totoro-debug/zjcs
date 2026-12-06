using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Pool;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeVisitorHost;
using Zjcs.Official.HomeVisitorMotion;
using Zjcs.Official.HomeVisitorSpots;
using Zjcs.Official.HomeVisitorViews;
using Object = UnityEngine.Object;

public static class HomeVisitorHostValidation
{
    const string Key="Zjcs.HomeVisitorHostValidation";
    static int checks,errors;
    static bool started;
    static void Need(bool value,string message) { if(!value) throw new Exception(message); checks++; }
    static FieldInfo Field(Type type,string name) { while(type!=null) { var field=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic); if(field!=null)return field;type=type.BaseType; } throw new Exception(name); }
    static void Set(object target,string name,object value)=>Field(target.GetType(),name).SetValue(target,value);
    static T Get<T>(object target,string name)=>(T)Field(target.GetType(),name).GetValue(target);
    static Transform Child(Transform parent,string name) { var g=new GameObject(name);g.transform.SetParent(parent,false);return g.transform; }
    static AssetGuidProxy<T> Proxy<T>(string guid) where T:Object { var p=new AssetGuidProxy<T>();Set(p,"mAssetGuid",guid);return p; }

    public static void Run()
    {
        string folder="Assets/Editor/HomeVisitorHostValidation/Generated"+Guid.NewGuid().ToString("N");
        AssetDatabase.CreateFolder("Assets/Editor/HomeVisitorHostValidation",folder.Substring(folder.LastIndexOf('/')+1));
        var controller=AnimatorController.CreateAnimatorControllerAtPath(folder+"/visitor.controller");
        controller.AddParameter("walk",AnimatorControllerParameterType.Bool);controller.AddParameter("idle",AnimatorControllerParameterType.Bool);
        controller.layers[0].stateMachine.AddState("Stand");EditorUtility.SetDirty(controller);AssetDatabase.SaveAssetIfDirty(controller);
        var model=new GameObject("VisitorHostRuleModel");model.AddComponent<Animator>().runtimeAnimatorController=controller;
        Child(model.transform,"Click").gameObject.AddComponent<BoxCollider>();
        PrefabUtility.SaveAsPrefabAsset(model,folder+"/model.prefab");Object.DestroyImmediate(model);
        foreach(bool player in new[]{false,true}) {
            var root=new GameObject(player?"PlayerView":"NpcView");root.SetActive(false);
            HomeVisitorView view=player?(HomeVisitorView)root.AddComponent<HomePlayerVisitorView>():root.AddComponent<HomeNpcVisitorView>();
            Set(view,"mWalkAnimParam","walk");Set(view,"mIdleAnimParam","idle");Set(view,"mDirNode",Child(root.transform,"Direction"));
            Set(view,"mSortingGroup",root.AddComponent<UnityEngine.Rendering.SortingGroup>());
            var gift=Child(root.transform,"Gift").gameObject;Set(view,"mGiftGo",gift);Set(view,"mGiftIconRenderer",gift.AddComponent<SpriteRenderer>());
            Set(view,"mAppearDuration",0f);Set(view,"mDisappearDuration",0f);
            Set(view,"mAppearPlayableProxy",Proxy<GameObject>(""));Set(view,"mDisappearPlayableProxy",Proxy<GameObject>(""));
            if(player) {
                var appearance=Child(root.transform,"Appearance");var anim=appearance.gameObject.AddComponent<Animator>();anim.runtimeAnimatorController=controller;
                Set(view,"mPlayerAppearance",appearance);Set(view,"mAnimator",anim);Set(view,"mClickObject",Child(root.transform,"Click").gameObject);
            } else { Set(view,"mSlot",Child(root.transform,"ModelSlot"));Set(view,"mGiftTransform",gift.transform); }
            PrefabUtility.SaveAsPrefabAsset(root,folder+(player?"/player.prefab":"/npc.prefab"));Object.DestroyImmediate(root);
        }
        SessionState.SetString(Key+".fixture",folder);SessionState.SetBool(Key,true);SessionState.SetInt(Key+".result",1);
        SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+180);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Hook();EditorApplication.isPlaying=true;
    }
    [InitializeOnLoadMethod] static void Hook() { if(!SessionState.GetBool(Key,false))return;started=false;EditorApplication.update-=Tick;EditorApplication.update+=Tick;EditorApplication.playModeStateChanged-=Mode;EditorApplication.playModeStateChanged+=Mode; }
    static void Mode(PlayModeStateChange state) { if(state!=PlayModeStateChange.EnteredEditMode||!SessionState.GetBool(Key,false))return;SessionState.SetBool(Key,false);EditorApplication.update-=Tick;EditorApplication.playModeStateChanged-=Mode;Application.logMessageReceived-=OnLog;EditorApplication.Exit(SessionState.GetInt(Key+".result",1)); }
    static void OnLog(string message,string stack,LogType type) { if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++; }
    static void Tick() {
        if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".deadline",0)){Debug.LogError("Visitor host checks timed out");EditorApplication.Exit(1);return;}
        if(started||!EditorApplication.isPlaying||EditorApplication.isCompiling)return;started=true;errors=0;Application.logMessageReceived+=OnLog;
        new GameObject("Visitor host checks").AddComponent<Runner>().StartCoroutine(Verify());
    }
    sealed class Runner:MonoBehaviour{}
    static IEnumerator Verify() {
        var steps=Steps();
        while(true) {
            bool more=false;object current=null;Exception error=null;
            try {more=steps.MoveNext();if(more)current=steps.Current;}catch(Exception e){error=e;}
            if(error!=null){Debug.LogException(error);break;}
            if(!more){if(errors!=0){Debug.LogError("Unexpected visitor-host diagnostics");break;}Debug.Log("HOME_VISITOR_HOST_PASSED: "+checks+" checks; native view queue/capacity, removal callbacks, pool reuse, refresh, home changes and subscription lifecycle");SessionState.SetInt(Key+".result",0);break;}
            yield return current;
        }
        (steps as IDisposable)?.Dispose();EditorApplication.isPlaying=false;
    }

    sealed class Token:IDisposable { public Action End;bool ended;public void Dispose(){if(ended)return;ended=true;End();} }
    sealed class Handle<T>:IHomeVisitorAsset<T> where T:Object {
        public T Result {get;set;}public Action End;
        public void Release(bool tryUnloadAsset){Need(tryUnloadAsset,"View assets retain the original try-unload release flag");End();}
    }
    // Only the external owners are fixtures; the host, state machine and native views are production types.
    sealed class Views:IHomeVisitorViewServices {
        public bool InMyHome=>true;public HomeVisitConfig Config{get;set;}public GameObject Model;public Sprite Icon;public int Assets,Inputs;
        public IDisposable SubscribeGameObjectClick(Action<GameObject> callback){Inputs++;return new Token{End=()=>Inputs--};}
        public void PopupReceiveBlessingCard(int index){throw new Exception("No physical or injected click belongs in a queue rule check");}
        public HomeVisitorItemInfo GetItemInfo(int id)=>new HomeVisitorItemInfo{Quality=2};
        public HomeVisitorNpcInfo GetNpcInfo(int id)=>new HomeVisitorNpcInfo{HomeFigureModel="fixture-model",BodyType=0};
        public IHomeVisitorAsset<T> LoadAssetByGuid<T>(string guid) where T:Object {Need(typeof(T)==typeof(Sprite)&&guid=="fixture-gift","Queue views load only their configured gift resource");Assets++;return new Handle<T>{Result=(T)(Object)Icon,End=()=>Assets--};}
        public IHomeVisitorAsset<GameObject> LoadPrefab(string path){Need(path=="fixture-model","Queue NPC views retain configured model lookup");Assets++;return new Handle<GameObject>{Result=Model,End=()=>Assets--};}
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays)=>Object.Instantiate(prefab,parent,worldPositionStays);
        public void Play(GameObject prefab,GameObject source,GameObject target){throw new Exception("Empty fixture effect proxies must not request a playable");}
        public void InitPlayerAppearance(Component appearance,long playerId,bool forceUpdateInfo,Action completed){Need(!forceUpdateInfo,"Self visitor keeps the original appearance update flag");completed();}
    }
    sealed class Host:IHomeVisitorHostServices {
        public long MainPlayerId=>42;public int MaxDisplayVisitorCount=>2;public IEnumerable<IHomeVisitorData> VisitorList=>Records;
        public readonly LinkedList<IHomeVisitorData> Records=new LinkedList<IHomeVisitorData>();public readonly List<HomeVisitorView> Created=new List<HomeVisitorView>();
        public readonly List<string> Disposed=new List<string>();public Views Views;public Action Change,Refresh;public Action<IHomeVisitorData> Add,Remove;public int Subscriptions;
        public IDisposable SubscribePostHomeChange(Action callback){Subscriptions++;Change+=callback;return new Token{End=()=>{Change-=callback;Disposed.Add("home");}};}
        public IDisposable SubscribeVisitorAdd(Action<IHomeVisitorData> callback){Subscriptions++;Add+=callback;return new Token{End=()=>{Add-=callback;Disposed.Add("add");}};}
        public IDisposable SubscribeVisitorRemove(Action<IHomeVisitorData> callback){Subscriptions++;Remove+=callback;return new Token{End=()=>{Remove-=callback;Disposed.Add("remove");}};}
        public IDisposable SubscribeVisitorRefresh(Action callback){Subscriptions++;Refresh+=callback;return new Token{End=()=>{Refresh-=callback;Disposed.Add("refresh");}};}
        public HomeVisitorView Instantiate(HomeVisitorView prefab,Transform parent,bool worldPositionStays){Need(!worldPositionStays,"Visitor host instantiates with original local positioning");var view=Object.Instantiate(prefab,parent,false);view.Services=Views;view.gameObject.SetActive(true);Created.Add(view);return view;}
        public void Append(IHomeVisitorData data){Records.AddLast(data);Add?.Invoke(data);}
        public void Delete(IHomeVisitorData data){Records.Remove(data);Remove?.Invoke(data);}
    }
    static HomeNpcVisitorData Npc(int id)=>new HomeNpcVisitorData(id,11,17,new DateTime(2020,1,1),new Dictionary<int,long>{{10,1}});
    static void Visible(GameObject root,params int[] ids) { Need(root.GetComponentsInChildren<HomeVisitorView>(true).Select(x=>x.Index).OrderBy(x=>x).SequenceEqual(ids.OrderBy(x=>x)),"Visible visitor identities follow the original queue: "+string.Join(",",ids)); }

    static IEnumerator Steps()
    {
        string folder=SessionState.GetString(Key+".fixture","");
        var config=ScriptableObject.CreateInstance<HomeVisitConfig>();var icons=new Zjcs.Official.ProfessionUI.MonoDictionary<int,AssetGuidProxy<Sprite>>();icons.Add(2,Proxy<Sprite>("fixture-gift"));Set(config,"mGiftIconAssetProxyDict",icons);
        var tex=new Texture2D(2,2);var icon=Sprite.Create(tex,new Rect(0,0,2,2),Vector2.zero);
        var views=new Views{Config=config,Icon=icon,Model=AssetDatabase.LoadAssetAtPath<GameObject>(folder+"/model.prefab")};
        var source=new Host{Views=views};var one=Npc(1);var two=Npc(2);var three=Npc(3);var four=Npc(4);
        source.Records.AddLast(one);source.Records.AddLast(two);source.Records.AddLast(three);
        var root=new GameObject("Visitor host");root.SetActive(false);
        var spots=root.AddComponent<HomeVisitorSpotManager>();Set(spots,"mRoadPoints",new[]{Vector3.zero,new Vector3(10,0,0)});
        spots.RandomRange=(a,b)=>b==1000000?500000:a;
        foreach(int x in new[]{4,7}) {var point=Child(root.transform,"Stand"+x);point.localPosition=new Vector3(x,0,0);var data=point.gameObject.AddComponent<HomeVisitorSpotData>();Set(data,"mStayTime",100f);}
        var manager=root.AddComponent<HomeVisitorManagerMono>();manager.Services=source;Set(manager,"mSlot",Child(root.transform,"Visitors"));Set(manager,"mSpotManager",spots);
        var prefabs=new Zjcs.Official.ProfessionUI.MonoDictionary<HomeVisitorType,HomeVisitorView>();
        prefabs.Add(HomeVisitorType.Npc,AssetDatabase.LoadAssetAtPath<GameObject>(folder+"/npc.prefab").GetComponent<HomeNpcVisitorView>());
        prefabs.Add(HomeVisitorType.Player,AssetDatabase.LoadAssetAtPath<GameObject>(folder+"/player.prefab").GetComponent<HomePlayerVisitorView>());Set(manager,"mVisitorViewDict",prefabs);
        root.SetActive(true);yield return null;yield return null;
        Visible(root,1,2);Need(source.Created.Count==2&&source.Subscriptions==4,"Enable subscribes once and respects configured initial display capacity");
        var pool=Get<ObjectPool<HomeVisitorController>>(manager,"mControllerPool");Need(pool.CountAll==2&&pool.CountInactive==0,"Initial visitors own two active pooled controllers");
        source.Delete(three);source.Append(four);Visible(root,1,2);Need(source.Created.Count==2,"Waiting removal and a full display queue create no additional view");
        var old=source.Created[0];source.Delete(one);Visible(root,1,2);Need(old,"Removal retains its native view until the disappearance callback");
        yield return null;yield return null;
        Visible(root,2,4);Need(!old&&source.Created.Count==3,"Disappearance destroys the old view and admits the next queued visitor");
        Need(pool.CountAll==2&&pool.CountInactive==0,"Replacement reuses the released controller rather than growing the pool");
        source.Append(four);source.Delete(four);yield return null;yield return null;
        Visible(root,2,4);Need(source.Created.Count==3,"Removing the exact queued duplicate leaves its displayed visitor intact");
        var self=new HomePlayerVisitorData(42,11,42,new DateTime(2020,1,1),new Dictionary<int,long>{{10,1}},42);
        source.Append(self);yield return null;yield return null;
        Visible(root,2,4,42);Need(pool.CountAll==3&&source.Created.Count==4,"Original self-player branch bypasses ordinary capacity without fictional player generation");
        var other=new HomePlayerVisitorData(70,11,7,new DateTime(2020,1,1),new Dictionary<int,long>{{10,1}},42);
        source.Append(other);source.Delete(other);yield return null;yield return null;
        Visible(root,2,4,42);Need(source.Created.Count==4,"Ordinary queued player follows the same capacity and removal path");
        source.Records.Clear();source.Records.AddLast(Npc(5));source.Records.AddLast(Npc(6));source.Records.AddLast(Npc(7));source.Refresh();
        yield return null;yield return null;
        Visible(root,5,6);Need(pool.CountAll==3&&pool.CountInactive==1,"Refresh releases old controllers before rebuilding the configured capacity");
        source.Records.Clear();source.Records.AddLast(Npc(8));source.Change();yield return null;yield return null;
        Visible(root,8);Need(pool.CountAll==3&&pool.CountInactive==2,"Home change rebuilds from the actual current visitor list");
        root.SetActive(false);Need(string.Join(",",source.Disposed)=="home,add,remove,refresh","Disable disposes host subscriptions in original registration order");
        int created=source.Created.Count;source.Append(Npc(9));Need(source.Created.Count==created,"Disabled host receives no visitor-add callback");
        root.SetActive(true);yield return null;yield return null;
        Visible(root,8,9);Need(source.Subscriptions==8,"Re-enable creates one fresh subscription set and reads current data");
        Object.Destroy(root);yield return null;yield return null;
        Need(source.Disposed.Count==8&&string.Join(",",source.Disposed.Skip(4))=="home,add,remove,refresh","Destruction disposes the current subscription set once");
        Need(views.Assets==0&&views.Inputs==0,"All spawned native views release resource handles and input subscriptions");
        Object.Destroy(config);Object.Destroy(icon);Object.Destroy(tex);
    }
}
