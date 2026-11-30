using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeActorGraphs;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeNavigation;
using Zjcs.Official.HomeEnvironmentTime;
using Zjcs.Official.NodeGraph;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeFurniture;
using Sex=Zjcs.Official.ProfessionUI.Sex;
using HomeSlotEntityData=Zjcs.Official.HomeEntityRuntime.HomeSlotEntityData;
using BehaviourActTiming=Zjcs.Official.HomeModelEnvironment.BehaviourActTiming;
using Object=UnityEngine.Object;

public static class HomeActorGraphRuntimeValidation
{
    static int checks;
    static readonly List<string> errors=new List<string>();
    static void Need(bool value,string message) { if(!value) throw new Exception(message);checks++; }
    static void OnLog(string message,string stack,LogType type)
    { if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert) errors.Add(message); }
    sealed class Clock : Zjcs.Official.HomeActorGraphs.IHomeEnvironmentManager
    {
        public float Seconds;
        public HomeDayTime StageHomeDayTime { get; set; }=new HomeDayTime { Hour=0,Minute=0 };
        public HomeDateTime HomeDateTime=>null;
        public float HomeRuntimeSeconds=>Seconds;
        public float PlayableDeltaTime=>.1f;
        public float HomeTimeScaleRuntime { get; set; }=2;
        public string CurrentPlayerBehaviour { get; set; }="";
    }
    sealed class Data : IHomeGraphHomeData,IHomeGraphPlayerData
    {
        public IHomeGraphPlayerData PlayerData=>this;
        public Sex Sex=>Sex.Male;
        public bool HasFurniture(EFurniture type)=>true;
    }
    sealed class Cache : IHomeRuntimeBindingCacheService
    {
        public HomeRuntimeBindingSnapshot Snapshot=new HomeRuntimeBindingSnapshot();
        public HomeRuntimeBindingSnapshot GetSnapshot(EHomeActorBindingProfile profile)=>Snapshot;
        public void MarkDirty() { }
    }
    sealed class Services : IHomeBehaviourServiceCenter,IHomeGraphActionEventPublisher,IHomeActorRenderStateService,IHomeGraphPlayableManager
    {
        public readonly Clock Clock=new Clock();
        public readonly Cache Cache=new Cache();
        public readonly HomeActorHostRegistry Registry=new HomeActorHostRegistry();
        public readonly List<ActionEventData> Events=new List<ActionEventData>();
        public readonly HomeNavigatorService Navigation;
        public Services() { Navigation=new HomeNavigatorService(Registry,Cache); }
        public IHomeActorHostRegistry ActorHostRegistry=>Registry;
        public IHomeNavigatorService NavigatorService=>Navigation;
        public IHomeActorRenderStateService ActorRenderStateService=>this;
        public IHomeRuntimeBindingCacheService RuntimeBindingCacheService=>Cache;
        public IHomeGraphPlayableManager PlayableManager=>this;
        public IHomeGraphHomeData HomeData { get; }=new Data();
        public Zjcs.Official.HomeActorGraphs.IHomeEnvironmentManager HomeEnvironmentManager=>Clock;
        public IHomeGraphActionEventPublisher ActionEventPublisher=>this;
        public Func<int,int,int> RandomRange=>(low,high)=>low;
        public bool IsPlaying=>true;
        public bool? MainPlayerNaturalTimeLimited=>false;
        public void Publish(ActionEventData value) { Events.Add(value); }
        public HomeServiceResult<HomeActorRenderState> ResolvePresetState(string presetId)
            =>HomeServiceResult<HomeActorRenderState>.Success(new HomeActorRenderState { SortingLayerName="HomeMid",SortingOrder=5 });
        public Object Play(GameObject prefab,GameObject target,object onEnd)=>target;
    }
    sealed class Host : IHomeActorExecutionHost,IHomeActorPlayClipExecutionHost,IHomeActorSleepExecutionHost,IDisposable
    {
        public readonly GameObject Root=new GameObject("IsolatedGraphHost");
        public readonly List<string> Commands=new List<string>();
        public float Alpha=1;
        public long ActorId=>10001;
        public HomeCharacterType ActorType=>HomeCharacterType.Player;
        public EHomeActorBindingProfile BindingProfile=>EHomeActorBindingProfile.Ground;
        public GameObject GameObject=>Root;
        public string MoveAnim=>"fixture_walk";
        public bool TrySnapToPos(Vector3 value) { Root.transform.position=value;Commands.Add("position");return true; }
        public bool TryPlayAnimation(string trigger) { Commands.Add("animation:"+trigger);return true; }
        public bool TryPlayClip(AnimationClip clip) { Commands.Add("clip:"+clip.name);return true; }
        public bool TryApplyRenderState(HomeActorRenderState value) { Commands.Add("sorting:"+value.SortingLayerName);return true; }
        public bool TrySetFadeAlpha(float value) { Alpha=value;Commands.Add("alpha");return true; }
        public void SetDirection(HorizontalDir value) { Commands.Add("direction:"+value); }
        public HomeAsyncRequestStartResult BeginMove(HomeActorMoveRequest request) { throw new Exception("This rule fixture must not substitute a movement implementation"); }
        public HomeAsyncRequestStatus PollMove(int id) { throw new Exception("Unexpected local movement poll"); }
        public void AbortMove(int id) { Commands.Add("abort-move"); }
        public HomeAsyncRequestStartResult BeginChannelAction(HomeActorChannelActionRequest request) { throw new Exception("This rule fixture must not substitute a channel graph"); }
        public HomeAsyncRequestStatus PollChannelAction(int id) { throw new Exception("Unexpected channel poll"); }
        public void AbortChannelAction(int id) { Commands.Add("abort-channel"); }
        public bool NeedWearSleepCloth()=>false;
        public bool IsWearingSleepCloth()=>false;
        public bool SetSleepClothAppearance(bool value) { throw new Exception("Unexpected sleep-cloth change in the rule fixture"); }
        public void Dispose() { Object.DestroyImmediate(Root); }
    }
    [Serializable] sealed class NativeInput { public NativeBinding[] items; }
    [Serializable] sealed class NativeBinding { public string group,kind,fields; public Pose[] chain; }
    [Serializable] sealed class Pose { public Vector3 position,scale;public Quaternion rotation; }
    sealed class BindingSource : Zjcs.Official.HomeEntityBindings.IHomeEntityManager,IHomeEntityDataAgent
    {
        public readonly List<HomeEntityData> Data=new List<HomeEntityData>();
        public IHomeEntityDataAgent EntityDataAgent=>this;
        public void GetDatas<T>(List<T> target) where T:HomeEntityData { foreach(var data in Data) if(data is T value) target.Add(value); }
    }
    public static void Run()
    {
        Application.logMessageReceived+=OnLog;
        var value=HomeNodeRuntimeState.Default;
        Need(!value.IsRunning && value.RunningStartTickIndex==-1,"Original runtime defaults");
        var resources=new Dictionary<string,Object>();
        try {
            using(var catalog=new HomeActorGraphCatalog(Resources.Load<TextAsset>("Home/ActorGraphs/catalog").text,(key,entry)=>{
                if(resources.TryGetValue(key,out var existing)) return existing;
                Object result=(string)entry["kind"]=="AnimationClip" ? (Object)new AnimationClip() : new GameObject("GraphResourceFixture");
                result.name=(string)entry["name"];resources.Add(key,result);return result;
            })) {
                int count=0,nodes=0,links=0;
                foreach(string key in catalog.GraphKeys.ToArray()) {
                    var graph=catalog.Load(key);count++;nodes+=graph.nodes.Count;
                    foreach(var node in graph.nodes) foreach(var port in node.Ports) links+=port.ConnectionCount;
                    Need(ReferenceEquals(graph,catalog.Load(key)),"Original graph identity cache");
                }
                Need(count==68 && nodes==740 && links==1334,"All original graph nodes and ordered connections are restored");
                CheckControlRules();
                CheckSleep(catalog);
                Need(errors.Count==0,"Unexpected graph diagnostics: "+string.Join(";",errors));
                Debug.Log("HOME_ACTOR_GRAPH_RUNTIME_PASSED: "+checks+" checks; 68 original graphs, 740 nodes and 1334 ordered connections; rule hosts/resource fixtures, not presentation acceptance");
            }
        } finally { foreach(var resource in resources.Values) if(resource) Object.DestroyImmediate(resource);Application.logMessageReceived-=OnLog; }
    }
    static void CheckControlRules()
    {
        Need(HomeGraphScheduleData.Wrap(null)==null,"Missing original home data stays null at the shared schedule boundary");
        var graph=ScriptableObject.CreateInstance<HomeActionGraph>();
        var services=new Services();
        var board=new HomeActorBlackboard { ActorId=10001,ActorType=HomeCharacterType.Player };
        var store=new HomeGraphNodeRuntimeStateStore();
        var context=HomeGraphExecutionContext.CreateActionContext(board,services,store);
        using(var host=new Host()) {
            services.Registry.RegisterHost(host);
            try {
                var wait=graph.AddNode<ActionWaitNode>();wait.DurationSeconds=0;
                Need(wait.Tick(context)==HomeGraphNodeStatus.Running && wait.Tick(context)==HomeGraphNodeStatus.Success,"Zero wait enters Running before completing");
                wait.DurationSeconds=3;context.CurrentRuntimeTime=5;
                Need(wait.Tick(context)==HomeGraphNodeStatus.Running,"Wait captures runtime start");
                context.CurrentRuntimeTime=10;
                Need(wait.Tick(context)==HomeGraphNodeStatus.Running,"Wait duration uses original home time scale");
                context.CurrentRuntimeTime=11;
                Need(wait.Tick(context)==HomeGraphNodeStatus.Success,"Wait completes at exact scaled duration");
                var planned=graph.AddNode<ActionWaitPlannedDurationNode>();board.PlannedDurationSeconds=7;
                context.CurrentRuntimeTime=20;planned.Tick(context);context.CurrentRuntimeTime=26;
                Need(planned.Tick(context)==HomeGraphNodeStatus.Running,"Planned duration already uses home runtime seconds");
                context.CurrentRuntimeTime=27;Need(planned.Tick(context)==HomeGraphNodeStatus.Success,"Planned wait does not scale the duration twice");
                planned.Tick(context);board.IsCurrentActionForceFinishing=true;
                Need(planned.Tick(context)==HomeGraphNodeStatus.Success && !store.GetState(planned.NodeId).IsRunning,"Forced finish releases sustain wait state");
                board.IsCurrentActionForceFinishing=false;
                var fade=graph.AddNode<ActionFadeNode>();fade.FromAlpha=.2f;fade.ToAlpha=.8f;fade.DurationSeconds=2;
                context.CurrentRuntimeTime=30;
                Need(fade.Tick(context)==HomeGraphNodeStatus.Running && Mathf.Abs(host.Alpha-.2f)<.0001,"Fade starts with original entry alpha");
                context.CurrentRuntimeTime=32;
                Need(fade.Tick(context)==HomeGraphNodeStatus.Running && Mathf.Abs(host.Alpha-.5f)<.0001,"Fade interpolates on the shared runtime clock");
                context.CurrentRuntimeTime=34;
                Need(fade.Tick(context)==HomeGraphNodeStatus.Success && Mathf.Abs(host.Alpha-.8f)<.0001,"Fade commits final alpha");
                fade.RollbackPresentation(context);Need(host.Alpha==1,"Interrupted presentation restores opaque alpha");
                board.SetCurrentStableRouteNode("space","route");board.SetCurrentTemporaryRouteEdgePosition("space","a","b",Vector3.one);
                Need(board.HasCurrentTemporaryRouteEdgePosition && board.CurrentRouteNodeId=="","Temporary move clears stale stable route state");
                board.SetCurrentStableUnitPoint("space","unit","point");
                Need(!board.HasCurrentTemporaryRouteEdgePosition && board.CurrentPointId=="point","Stable target clears temporary route-edge state");
                var frequency=board.GetOrCreateFrequencyData();
                Need(ReferenceEquals(frequency,board.GetOrCreateFrequencyData()),"Actor frequency owner keeps its original daily cache");
            } finally { foreach(var node in graph.nodes) Object.DestroyImmediate(node);Object.DestroyImmediate(graph); }
        }
    }
    static void CheckSleep(HomeActorGraphCatalog catalog)
    {
        var roots=new List<GameObject>();
        var input=JsonUtility.FromJson<NativeInput>(File.ReadAllText(Environment.GetEnvironmentVariable("ZJCS_HOME_ACTOR_GRAPH_BINDINGS")));
        var source=new BindingSource();
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.FindAssets("t:Prefab",new[]{"Assets/Official/Home/House"})
            .Select(AssetDatabase.GUIDToAssetPath).Single(path=>path.EndsWith("/House.prefab",StringComparison.Ordinal)));
        source.Data.AddRange(prefab.GetComponentsInChildren<HomeEntityData>(true));
        var slot=prefab.GetComponentsInChildren<HomeSlotEntityData>(true).Single().FurnitureDict[EFurniture.Bed];
        foreach(var item in input.items.Where(value=>value.group=="Ground" || value.group=="Bed")) {
            Transform parent=null;
            if(item.group=="Bed") {
                var room=new GameObject("ActualOriginalBedSlotPose");roots.Add(room);
                room.transform.SetPositionAndRotation(slot.position,slot.rotation);room.transform.localScale=slot.lossyScale;parent=room.transform;
            }
            for(int i=item.chain.Length-1;i>=0;i--) {
                var root=new GameObject("ActualOriginalBindingPose");roots.Add(root);root.transform.SetParent(parent,false);
                root.transform.localPosition=item.chain[i].position;root.transform.localRotation=item.chain[i].rotation;root.transform.localScale=item.chain[i].scale;parent=root.transform;
            }
            var authoring=parent.gameObject.AddComponent<HomeBindingAuthoring>();JsonUtility.FromJsonOverwrite(item.fields,authoring);source.Data.Add(authoring);
        }
        var profiles=new Dictionary<EHomeActorBindingProfile,HomeRuntimeBindingSnapshot>();
        new HomeBindingCacheBuilder().BuildSnapshots(source,profiles);
        var services=new Services();services.Cache.Snapshot=profiles[EHomeActorBindingProfile.Ground];
        var sleep=services.Cache.Snapshot.SelectUnitPoint("Sleep").Value;
        var behaviourCatalog=ScriptableObject.CreateInstance<HomeActionBehaviourCatalog>();
        JsonUtility.FromJsonOverwrite(Resources.Load<TextAsset>("Home/ActorSchedule/player-catalog").text,behaviourCatalog);
        using(var host=new Host()) {
            services.Registry.RegisterHost(host);
            var board=new HomeActorBlackboard { ActorId=host.ActorId,ActorType=host.ActorType,BindingProfile=host.BindingProfile,
                BehaviourCatalog=behaviourCatalog,CurrentSpaceId=sleep.SpaceId,CurrentUnitId=sleep.UnitId,CurrentPointId=sleep.PointId };
            var notifications=new List<string>();
            var orchestrator=new HomeBehaviourGraphOrchestrator((HomeDecisionGraph)catalog.Load(catalog.PlayerDecisionGraphKey),board,services,
                proxy=>(HomeActionGraph)catalog.Load(proxy.AssetGuid),(id,timing,immediate)=>notifications.Add(id+":"+timing+":"+immediate));
            try {
                Need(orchestrator.Start(),"Actual player decision graph starts");
                for(int i=0;i<300 && !services.Events.Any(value=>value.EventName=="Quilt" && value.BoolParam);i++) {
                    orchestrator.Tick();services.Clock.Seconds+=.1f;
                }
                Need(board.SelectedBehaviourId=="Sleep" && services.Events.Any(value=>value.EventName=="Quilt" && value.BoolParam),"Real decision graph enters real Sleep graph and publishes the quilt event");
                Need(notifications.Contains("Sleep:EnterEnd:True") && services.Clock.CurrentPlayerBehaviour=="Sleep","Original first-entry notification updates the shared current behaviour");
                Need(host.Commands.Any(value=>value.StartsWith("clip:")),"Original Sleep entry calls the explicit override-clip host");
                int before=services.Events.Count;
                for(int i=0;i<10;i++) { orchestrator.Tick();services.Clock.Seconds+=.1f; }
                Need(!services.Events.Skip(before).Any(value=>value.EventName=="Quilt" && !value.BoolParam),"Sleep sustain keeps the quilt active before planned duration");
                orchestrator.ForceFinishBehaviour("Sleep");
                for(int i=0;i<300 && !services.Events.Any(value=>value.EventName=="Quilt" && !value.BoolParam);i++) {
                    orchestrator.Tick();services.Clock.Seconds+=.1f;
                }
                Need(services.Events.Any(value=>value.EventName=="Quilt" && !value.BoolParam),"Force finish executes the original quilt-release exit node");
                Need(host.Commands.Any(value=>value.StartsWith("animation:")),"Original Sleep exit calls the explicit animation host");
                orchestrator.Stop();
                Need(notifications.Contains("Sleep:ExitEnd:False") && services.Clock.CurrentPlayerBehaviour=="","Stop publishes original exit and clears the current behaviour");
                Need(!orchestrator.IsRunning && host.Alpha==1,"Stop resets original graph state and restores opaque presentation");
                services.Events.Clear();notifications.Clear();
                orchestrator.RestartWithImmediateEntry();
                Need(orchestrator.IsRunning,"Original immediate-entry reset can restart from an interrupted pose");
                for(int i=0;i<300 && !services.Events.Any(value=>value.EventName=="Quilt" && value.BoolParam);i++) {
                    orchestrator.Tick();services.Clock.Seconds+=.1f;
                }
                Need(services.Events.Any(value=>value.EventName=="Quilt" && value.BoolParam),"Restart reacquires the original sleep action event");
                orchestrator.Abort();
                Need(services.Events.Last(value=>value.EventName=="Quilt").BoolParam==false,"Abort rolls back the active original quilt event");
                Need(!orchestrator.IsRunning && host.Alpha==1 && services.Clock.CurrentPlayerBehaviour=="","Abort clears behaviour and presentation without stale activity");
            } finally { orchestrator.Stop();Object.DestroyImmediate(behaviourCatalog);foreach(var root in roots) if(root) Object.DestroyImmediate(root); }
        }
    }
}
