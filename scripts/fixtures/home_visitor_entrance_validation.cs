using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Spine.Unity;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeVisitorEntrance;
using Zjcs.Official.MapTracking;
using Zjcs.Official.WorldUI;
using TMPro;
using Object=UnityEngine.Object;

public static class HomeVisitorEntranceValidation
{
    const string Key="Zjcs.HomeVisitorEntranceValidation";
    static bool started;static int checks,errors;
    static void Need(bool value,string message){if(!value)throw new Exception(message);checks++;}
    static FieldInfo Field(Type type,string name){while(type!=null){var f=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic);if(f!=null)return f;type=type.BaseType;}throw new Exception(name);}
    static void Set(object target,string name,object value)=>Field(target.GetType(),name).SetValue(target,value);
    static void Tap(HomeVisitor target)=>typeof(HomeVisitor).GetMethod("OnValidClick",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(target,null);
    public static void Run(){SessionState.SetBool(Key,true);SessionState.SetInt(Key+".result",1);SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+180);EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Hook();EditorApplication.isPlaying=true;}
    [InitializeOnLoadMethod]static void Hook(){if(!SessionState.GetBool(Key,false))return;started=false;EditorApplication.update-=Tick;EditorApplication.update+=Tick;EditorApplication.playModeStateChanged-=Mode;EditorApplication.playModeStateChanged+=Mode;}
    static void Mode(PlayModeStateChange state){if(state!=PlayModeStateChange.EnteredEditMode||!SessionState.GetBool(Key,false))return;SessionState.SetBool(Key,false);EditorApplication.update-=Tick;EditorApplication.playModeStateChanged-=Mode;Application.logMessageReceived-=OnLog;EditorApplication.Exit(SessionState.GetInt(Key+".result",1));}
    static void OnLog(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Tick(){if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".deadline",0)){Debug.LogError("Visitor entrance checks timed out");EditorApplication.Exit(1);return;}if(started||!EditorApplication.isPlaying||EditorApplication.isCompiling)return;started=true;errors=0;Application.logMessageReceived+=OnLog;new GameObject("Visitor entrance checks").AddComponent<Runner>().StartCoroutine(Verify());}
    sealed class Runner:MonoBehaviour{}
    static IEnumerator Verify(){var steps=Steps();while(true){bool more=false;object current=null;Exception error=null;try{more=steps.MoveNext();if(more)current=steps.Current;}catch(Exception e){error=e;}if(error!=null){Debug.LogException(error);break;}if(!more){if(errors!=0){Debug.LogError("Unexpected visitor entrance diagnostics");break;}Debug.Log("HOME_VISITOR_ENTRANCE_PASSED: "+checks+" checks; original NPC readiness, count/Spine state, candidate/visit guards and subscription cancellation");SessionState.SetInt(Key+".result",0);break;}yield return current;}(steps as IDisposable)?.Dispose();EditorApplication.isPlaying=false;}

    sealed class Token:IDisposable{public Action End;bool done;public void Dispose(){if(done)return;done=true;End();}}
    sealed class Npcs:IHomeVisitorNpcSource
    {
        public int Count;public int NotSetNPCCount=>Count;public int Subscribed,Disposed,Refreshed;public Action Changed;public readonly List<string> Calls=new List<string>();
        public IDisposable SubscribeRefresh(Action callback){Subscribed++;Calls.Add("subscribe");Changed+=callback;return new Token{End=()=>{Disposed++;Changed-=callback;}};}
        public void Refresh(){Refreshed++;Calls.Add("refresh");Changed?.Invoke();}
    }
    sealed class Services:IHomeVisitorEntranceServices
    {
        public IHomeVisitorNpcSource Source;public IHomeVisitorNpcSource NpcSource=>Source;
        public bool Limited,Disabled;public bool IsHomeVisitFunctionLimited=>Limited;public bool IsHomeVisitServerDisabled=>Disabled;
        public int Tips,Visits,Error;public IHomeVisitorNpcSource TipSource;
        public void PopupVisitorTip(IHomeVisitorNpcSource source){Tips++;TipSource=source;}
        public void PopupHomeVisitList(){Visits++;}
        public void ShowError(int textId){Error=textId;}
    }
    sealed class Input:IInputOperationModule
    {
        public bool Enable{get;set;}public int Hooks,Unhooks;public readonly HashSet<Delegate> Callbacks=new HashSet<Delegate>();
        public void HookOnInput<T>(Action<T> callback)where T:IInputOperationResult{Hooks++;Need(Callbacks.Add(callback),"Entrance input registers exactly once");}
        public void UnhookOnInput<T>(Action<T> callback)where T:IInputOperationResult{Unhooks++;Need(Callbacks.Remove(callback),"Destroyed entrance releases its owned click callback");}
        public long Block<T>()where T:IInputOperationResult=>throw new Exception("No block belongs to the entrance");
        public long Block(InputOperationLayer layer)=>throw new Exception("No block belongs to the entrance");
        public void Unblock(long signature)=>throw new Exception("No block belongs to the entrance");
    }
    sealed class Context:IHomeSceneClickContext{public bool InMyHome=>true;public bool AllNoTipWindowsClosed=>true;}
    sealed class Counter:CountRedDotBase{public long Count;public override void SetCount(long count){Count=count;}}
    [Serializable]sealed class FixtureRoots{public string[] Roots;}

    static SkeletonDataAsset OriginalSkeleton()
    {
        var roots=JsonUtility.FromJson<FixtureRoots>(System.IO.File.ReadAllText(System.IO.Path.Combine(Application.dataPath,"Editor/HomeVisitorEntranceValidation/source-roots.json")));
        foreach(string id in AssetDatabase.FindAssets("t:SkeletonDataAsset",roots.Roots)){
            var asset=AssetDatabase.LoadAssetAtPath<SkeletonDataAsset>(AssetDatabase.GUIDToAssetPath(id));
            if(asset&&asset.GetSkeletonData(false)?.Animations.Count>=2)return asset;
        }
        throw new Exception("Bind an already validated original house skeleton with two actual animation states");
    }
    static HomeVisitor Build(Services services,Input input,SkeletonDataAsset asset,out GameObject root,out Counter counter,out SkeletonAnimation skeleton)
    {
        root=new GameObject("Original entrance controller");root.SetActive(false);
        var node=new GameObject("Original Spine target");node.SetActive(false);node.transform.SetParent(root.transform,false);
        skeleton=node.AddComponent<SkeletonAnimation>();skeleton.skeletonDataAsset=asset;skeleton.loop=true;node.SetActive(true);
        var count=new GameObject("Count fixture");count.transform.SetParent(root.transform,false);counter=count.AddComponent<Counter>();
        var visitor=root.AddComponent<HomeVisitor>();visitor.Services=services;visitor.InputOperationModule=input;visitor.HomeData=new Context();
        Set(visitor,"mCountRedDot",counter);Set(visitor,"mSkeletonAnimation",skeleton);
        var animations=asset.GetSkeletonData(false).Animations;
        Set(visitor,"mHasVisitorAnim",animations.Items[0].Name);Set(visitor,"mNoVisitorAnim",animations.Items[1].Name);
        return visitor;
    }

    static IEnumerator Steps()
    {
        CheckSpriteCounter();
        var asset=OriginalSkeleton();Need(asset,"Entrance rule check uses an actual original Spine asset");
        var animations=asset.GetSkeletonData(false).Animations;string has=animations.Items[0].Name,none=animations.Items[1].Name;
        var services=new Services{Limited=true,Disabled=true};var input=new Input();
        var visitor=Build(services,input,asset,out var root,out var count,out var skeleton);
        root.SetActive(true);yield return null;yield return null;
        Need(input.Hooks==1,"Unity Start uses the shared original scene-click base");
        var npcs=new Npcs{Count=3};services.Source=npcs;yield return null;yield return null;
        Need(npcs.Subscribed==1&&npcs.Refreshed==1&&string.Join(",",npcs.Calls)=="subscribe,refresh","Readiness wait registers before requesting the first NPC refresh");
        Need(count.gameObject.activeSelf&&count.Count==3&&skeleton.AnimationName==has,"Candidate refresh updates count visibility and actual Spine animation together");
        Tap(visitor);Need(services.Tips==1&&services.TipSource==npcs&&services.Visits==0&&services.Error==0,"Candidates open their NPC tip before home-visit restrictions are considered");
        npcs.Count=0;npcs.Refresh();Need(!count.gameObject.activeSelf&&skeleton.AnimationName==none,"No candidates hide the count and select the authored empty state");
        Tap(visitor);Need(services.Visits==0&&services.Error==0,"Original local function limit returns without opening a visit window");
        services.Limited=false;Tap(visitor);Need(services.Error==53892&&services.Visits==0,"Server-function restriction preserves the original error text ID");
        services.Disabled=false;Tap(visitor);Need(services.Visits==1,"Available no-candidate branch invokes the original visit-list window service");
        root.SetActive(false);Need(npcs.Disposed==1&&npcs.Changed==null,"Disable cancels the owned wait and releases its NPC refresh listener");
        npcs.Count=5;npcs.Refresh();Need(count.Count==3,"A disabled entrance receives no later NPC refresh callback");
        root.SetActive(true);yield return null;yield return null;
        Need(npcs.Subscribed==2&&count.Count==5&&count.gameObject.activeSelf&&skeleton.AnimationName==has,"Re-enable creates a fresh readiness wait and refreshes current candidates");
        Need(input.Hooks==1,"Re-enable keeps the original once-only scene-click subscription");
        Object.Destroy(root);yield return null;yield return null;
        Need(npcs.Disposed==2&&input.Unhooks==1&&input.Callbacks.Count==0,"Destruction releases NPC and common scene-input ownership once");

        var pending=new Services();var pendingInput=new Input();
        Build(pending,pendingInput,asset,out var waiting,out var pendingCount,out var pendingSkeleton);
        waiting.SetActive(true);yield return null;yield return null;waiting.SetActive(false);
        var late=new Npcs{Count=8};pending.Source=late;yield return null;yield return null;
        Need(late.Subscribed==0&&late.Refreshed==0,"Cancellation before NPC readiness prevents a late registration or refresh");
        Object.Destroy(waiting);yield return null;yield return null;
        Need(pendingInput.Unhooks==1&&pendingInput.Callbacks.Count==0,"A cancelled pending entrance also releases its common input subscription");
    }

    static void CheckSpriteCounter()
    {
        var root=new GameObject("Original sprite count rules");root.SetActive(false);
        root.AddComponent<TextMeshPro>();var label=root.AddComponent<WorldMultiLanguageText>();
        label.Localizer=key=>key;label.FontProvider=()=>null;
        var count=root.AddComponent<Zjcs.Official.HomeVisitorEntrance.CountRedDotSprite>();
        var state=WorldStateSwitcher<bool>.FromBindings(root,Array.Empty<IWorldStateConfig>());
        Set(count,"mCountLanguage",label);Set(count,"mIsMaxStateSwitcher",state);
        count.SetCount(0);Need(!state.State&&label.Text=="0","Sprite count uses the shared original formatted label for zero");
        count.SetCount(98);Need(!state.State&&label.Text=="98","Sprite count retains exact values below its authored maximum");
        count.SetCount(99);Need(state.State&&label.Text=="98","Maximum threshold selects its state without rewriting the hidden numeric label");
        count.SetCount(long.MaxValue);Need(state.State,"Sprite count keeps the original long comparison without narrowing or overflow");
        count.SetCount(-2);Need(!state.State&&label.Text=="-2","Returning below the maximum refreshes the label without an invented clamp");
        Set(count,"mMaxCount",7L);count.SetCount(6);Need(!state.State&&label.Text=="6","Sprite count reads its actual serialized threshold");
        count.SetCount(7);Need(state.State&&label.Text=="6","A configured threshold retains its inclusive original boundary");
        Object.Destroy(root);
    }
}
