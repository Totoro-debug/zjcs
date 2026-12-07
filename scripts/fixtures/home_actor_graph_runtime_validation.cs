using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using Newtonsoft.Json.Linq;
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
        public float Delta=.1f;
        public HomeDayTime StageHomeDayTime { get; set; }=new HomeDayTime { Hour=0,Minute=0 };
        public HomeDateTime HomeDateTime=>null;
        public float HomeRuntimeSeconds=>Seconds;
        public float PlayableDeltaTime=>Delta;
        public float HomeTimeScaleRuntime { get; set; }=2;
        public string CurrentPlayerBehaviour { get; set; }="";
    }
    sealed class Data : IHomeGraphHomeData,IHomeGraphPlayerData
    {
        public IHomeGraphPlayerData PlayerData=>this;
        public Sex Sex=>Sex.Male;
        public Zjcs.Official.ProfessionUI.Profession BaseProfession { get; set; } = Zjcs.Official.ProfessionUI.Profession.Zhanshi;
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
        public GameObject PlayedPrefab,PlayedSource,PlayedTarget;
        public Object Play(GameObject prefab,GameObject source,GameObject target)
        { PlayedPrefab=prefab;PlayedSource=source;PlayedTarget=target;return source; }
    }
    sealed class Host : IHomeActorExecutionHost,IHomeActorPlayClipExecutionHost,IHomeActorSleepExecutionHost,
        IHomeActorExecutionRuntimeContext,IHomeActorGraphLoader,IDisposable
    {
        public readonly GameObject Root=new GameObject("IsolatedGraphHost");
        public readonly List<string> Commands=new List<string>();
        public float Alpha=1;
        public readonly HomeActorMoveRuntime Move;
        public readonly HomeActorChannelActionRuntime Channel;
        public int LocalMoveBegins,ChannelBegins,ChannelSuccesses,GraphLoads,GraphReleases,LastMoveId,LastChannelId;
        Services services;
        HomeActorBlackboard board;
        HomeActorGraphCatalog catalog;
        public Host() { Move=new HomeActorMoveRuntime(this);Channel=new HomeActorChannelActionRuntime(this); }
        public void Bind(Services services,HomeActorBlackboard board,HomeActorGraphCatalog catalog=null)
        { this.services=services;this.board=board;this.catalog=catalog; }
        public Transform ActorTransform=>Root.transform;
        public float ActorPlayableDeltaTime=>services?.Clock.Delta ?? .1f;
        public HomeActorBlackboard ActorBlackboard=>board;
        public IHomeBehaviourServiceCenter ExecutionBehaviourServiceCenter=>services;
        public IHomeActorGraphLoader ExecutionResourceLoader=>this;
        public string ExecutionLogName=>"IsolatedOriginalGraphHost";
        public float ResolveMoveSpeed(float value)=>HomePlayerMovementPolicy.ResolveMoveSpeed(value);
        public void OnChannelActionSucceeded(HomeActorChannelActionRequest request) { ChannelSuccesses++; }
        sealed class Lease : IHomeActionGraphOperationHandle
        {
            readonly Host host;
            bool released;
            public HomeActionGraph Result { get; }
            public Lease(Host host,HomeActionGraph graph) { this.host=host;Result=graph; }
            public void Release(bool tryUnloadAsset) {
                if(released) throw new Exception("A graph lease was released more than once");
                if(!tryUnloadAsset) throw new Exception("Original channel did not request resource unloading");
                released=true;host.GraphReleases++;
            }
        }
        public IHomeActionGraphOperationHandle LoadActionGraph(string guid)
        { GraphLoads++;return new Lease(this,(HomeActionGraph)catalog.Load(guid)); }
        public long ActorId=>10001;
        public HomeCharacterType ActorType=>HomeCharacterType.Player;
        public EHomeActorBindingProfile BindingProfile=>EHomeActorBindingProfile.Ground;
        public GameObject GameObject=>Root;
        public string MoveAnim=>"fixture_walk";
        public bool TrySnapToPos(Vector3 value) { Commands.Add("position");return Move.TrySnapToPos(value); }
        public bool TryPlayAnimation(string trigger) { Commands.Add("animation:"+trigger);return true; }
        public bool TryPlayClip(AnimationClip clip) { Commands.Add("clip:"+clip.name);return true; }
        public bool TryApplyRenderState(HomeActorRenderState value) { Commands.Add("sorting:"+value.SortingLayerName);return true; }
        public bool TrySetFadeAlpha(float value) { Alpha=value;Commands.Add("alpha");return true; }
        public void SetDirection(HorizontalDir value) { Commands.Add("direction:"+value);Move.SetDirection(value); }
        public HomeAsyncRequestStartResult BeginMove(HomeActorMoveRequest request)
        { LocalMoveBegins++;var result=Move.BeginMove(request);if(result.IsAccepted) LastMoveId=result.RequestId;return result; }
        public HomeAsyncRequestStatus PollMove(int id)=>Move.PollMove(id);
        public void AbortMove(int id) { Commands.Add("abort-move");Move.AbortMove(id); }
        public HomeAsyncRequestStartResult BeginChannelAction(HomeActorChannelActionRequest request)
        { ChannelBegins++;var result=Channel.BeginChannelAction(request);if(result.IsAccepted) LastChannelId=result.RequestId;return result; }
        public HomeAsyncRequestStatus PollChannelAction(int id)=>Channel.PollChannelAction(id);
        public void AbortChannelAction(int id) { Commands.Add("abort-channel");Channel.AbortChannelAction(id); }
        public bool NeedWearSleepCloth()=>false;
        public bool IsWearingSleepCloth()=>false;
        public bool SetSleepClothAppearance(bool value) { throw new Exception("Unexpected sleep-cloth change in the rule fixture"); }
        public void Dispose() { Channel.Cleanup();Move.Cleanup();Object.DestroyImmediate(Root); }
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
        var provider=XNodeReflectionHelper.CreateProvider();
        var registered=provider.GetAllTypes();
        var actorTypes=typeof(HomeGraphNodeBase).Assembly.GetTypes()
            .Where(type=>!type.IsAbstract && typeof(HomeGraphNodeBase).IsAssignableFrom(type)).ToArray();
        Need(provider is XNodeReflectionProvider && registered.Count==34,
            "Use the original explicit Home registry even when APK extraction assemblies are loaded");
        Need(new HashSet<Type>(registered).SetEquals(actorTypes),
            "Every migrated concrete Home node has exactly one original registry entry");
        var value=HomeNodeRuntimeState.Default;
        Need(!value.IsRunning && value.RunningStartTickIndex==-1,"Original runtime defaults");
        var resources=new Dictionary<string,Object>();
        var clipCatalog=HomeActorAnimationClipCatalog.Load();
        try {
            using(var catalog=new HomeActorGraphCatalog(Resources.Load<TextAsset>("Home/ActorGraphs/catalog").text,(key,entry)=>{
                if(resources.TryGetValue(key,out var existing)) return existing;
                if((string)entry["kind"]=="AnimationClip") return clipCatalog.Resolve(key,entry);
                Object result=new GameObject("GraphResourceFixture");
                result.name=(string)entry["name"];resources.Add(key,result);return result;
            })) {
                int count=0,nodes=0,links=0;
                foreach(string key in catalog.GraphKeys.ToArray()) {
                    var graph=catalog.Load(key);count++;nodes+=graph.nodes.Count;
                    foreach(var node in graph.nodes) foreach(var port in node.Ports) links+=port.ConnectionCount;
                    Need(ReferenceEquals(graph,catalog.Load(key)),"Original graph identity cache");
                }
                Need(count==68 && nodes==740 && links==1334,"All original graph nodes and ordered connections are restored");
                CheckNativeClips(clipCatalog);
                CheckControlRules();
                CheckRenderStateRules();
                CheckMovementRules();
                CheckSleep(catalog);
                Need(errors.Count==0,"Unexpected graph diagnostics: "+string.Join(";",errors));
                Debug.Log("HOME_ACTOR_GRAPH_RUNTIME_PASSED: "+checks+" checks; 68 original graphs, 740 nodes, 1334 ordered connections and actual original animation clips; rule hosts/Playable fixtures, not presentation acceptance");
            }
        } finally { foreach(var resource in resources.Values) if(resource) Object.DestroyImmediate(resource);Application.logMessageReceived-=OnLog; }
    }
    static void CheckNativeClips(HomeActorAnimationClipCatalog clips)
    {
        var source=JObject.Parse(Resources.Load<TextAsset>("Home/ActorGraphs/catalog").text);
        var bindings=((JObject)source["resources"]).Properties().Where(value=>(string)value.Value["kind"]=="AnimationClip").ToArray();
        Need(bindings.Length==33,"All actual original graph clip identities are present");
        var ladder=bindings.Where(value=>(string)value.Value["name"]=="home/climbStairs_02").ToArray();
        Need(ladder.Length==2 && clips.Resolve(ladder[0].Name,(JObject)ladder[0].Value)!=clips.Resolve(ladder[1].Name,(JObject)ladder[1].Value),
            "Male and female ladder clips keep distinct original Unity objects");
        foreach(string sex in new[]{"Male","Female"}) foreach(string profession in new[]{"Zhanshi","Fashi"}) {
            var original=Resources.Load<RuntimeAnimatorController>("Home/NativeAnimators/Anim/Home/"+sex+"_Home_"+profession+"_Controller");
            Need(original,"Original controller is available: "+sex+"/"+profession);
            var root=new GameObject("OriginalGraphAnimationControllerCheck");
            var animator=root.AddComponent<Animator>();var controller=new AnimatorOverrideController(original);
            animator.runtimeAnimatorController=controller;animator.cullingMode=AnimatorCullingMode.AlwaysAnimate;animator.Update(0);
            try {
                foreach(var binding in bindings) {
                    var clip=clips.Resolve(binding.Name,(JObject)binding.Value);
                    Need(ReferenceEquals(clip,clips.Resolve(binding.Name,(JObject)binding.Value)),"Original clip binding preserves object identity");
                    string trigger=clip.isLooping ? "HomeLoop" : "HomeOnce";
                    controller[trigger]=clip;animator.ResetTrigger("HomeLoop");animator.ResetTrigger("HomeOnce");
                    animator.SetTrigger(trigger);animator.Update(0);animator.Update(.05f);
                    Need(animator.GetCurrentAnimatorClipInfo(0).Concat(animator.GetNextAnimatorClipInfo(0)).Any(value=>value.clip==clip),
                        "Original controller plays actual graph clip: "+sex+"/"+profession+"/"+clip.name);
                }
            } finally { Object.DestroyImmediate(root);Object.DestroyImmediate(controller); }
        }
    }
    static void CheckControlRules()
    {
        Need(HomeGraphScheduleData.Wrap(null)==null,"Missing original home data stays null at the shared schedule boundary");
        var graph=ScriptableObject.CreateInstance<HomeActionGraph>();
        var services=new Services();
        var board=new HomeActorBlackboard { ActorId=10001,ActorType=HomeCharacterType.Player };
        var store=new HomeGraphNodeRuntimeStateStore();
        var context=HomeGraphExecutionContext.CreateActionContext(board,services,store);
        var playablePrefab=new GameObject("OriginalPlayableBoundaryFixture");
        using(var host=new Host()) {
            services.Registry.RegisterHost(host);
            try {
                var playable=graph.AddNode<ActionPlayableNode>();
                playable.PlayablePrefab=playablePrefab;
                Need(playable.Tick(context)==HomeGraphNodeStatus.Success && services.PlayedPrefab==playablePrefab
                    && services.PlayedSource==host.Root && services.PlayedTarget==null,
                    "Original playable node binds the actor as source and keeps its absent target");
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
                var profession=graph.AddNode<ActionProfessionConditionNode>();
                var finish=graph.AddNode<ActionFinishNode>();
                var branchWait=graph.AddNode<ActionWaitNode>();branchWait.DurationSeconds=0;
                profession.GetOutputPort("ZhanShi").Connect(finish.GetInputPort("Input"));
                profession.GetOutputPort("FaShi").Connect(branchWait.GetInputPort("Input"));
                ((Data)services.HomeData).BaseProfession=Zjcs.Official.ProfessionUI.Profession.Zhanshi;
                Need(profession.Tick(context)==HomeGraphNodeStatus.Success,
                    "Original warrior profession branch reaches the finish node");
                ((Data)services.HomeData).BaseProfession=Zjcs.Official.ProfessionUI.Profession.Fashi;
                Need(profession.Tick(context)==HomeGraphNodeStatus.Running,
                    "Original mage profession branch reaches its distinct waiting node");
                var decisionSuccess=ScriptableObject.CreateInstance<DecisionSuccessNode>();
                var decisionFailure=ScriptableObject.CreateInstance<DecisionFailureNode>();
                try {
                    Need(decisionSuccess.Tick(context)==HomeGraphNodeStatus.Success,
                        "Original decision success node returns Success");
                    Need(decisionFailure.Tick(context)==HomeGraphNodeStatus.Failure,
                        "Original decision failure node returns Failure");
                } finally {Object.DestroyImmediate(decisionSuccess);Object.DestroyImmediate(decisionFailure);}
            } finally { foreach(var node in graph.nodes) Object.DestroyImmediate(node);Object.DestroyImmediate(graph);Object.DestroyImmediate(playablePrefab); }
        }
    }
    static void CheckRenderStateRules()
    {
        var root=new GameObject("OriginalActorRenderStateFixture");
        try {
            var renderer=root.AddComponent<MeshRenderer>();renderer.sortingOrder=3;
            var group=root.AddComponent<UnityEngine.Rendering.SortingGroup>();group.sortingOrder=9;
            var controller=new HomeActorRenderStateController(group,renderer);
            Need(controller.TryApply(new HomeActorRenderState { SortingLayerName="Default",SortingOrder=17 })
                && group.sortingOrder==17 && renderer.sortingOrder==3,"Original actor sorting prefers its SortingGroup");
            Need(!controller.TryApply(default) && group.sortingOrder==17,"Invalid actor sorting preserves the current override");
            Need(controller.TryApply(new HomeActorRenderState { SortingLayerName="Default",SortingOrder=21 }),"Actor sorting may replace an active override");
            controller.Clear();controller.Clear();
            Need(group.sortingOrder==9 && renderer.sortingOrder==3,"Repeated overrides restore the original sorting rather than the previous override");
            controller=new HomeActorRenderStateController(null,renderer);
            Need(controller.TryApply(new HomeActorRenderState { SortingLayerName="Default",SortingOrder=12 })
                && renderer.sortingOrder==12,"Original actor sorting falls back to its Renderer");
            controller.Clear();Need(renderer.sortingOrder==3,"Renderer sorting restores its captured original state");
        } finally { Object.DestroyImmediate(root); }
    }
    static void CheckMovementRules()
    {
        var services=new Services();services.Clock.Delta=.25f;
        var parent=new GameObject("OriginalMovementParentPose");parent.transform.position=new Vector3(10,20,30);
        try {
            using(var host=new Host()) {
                host.Bind(services,new HomeActorBlackboard());host.Root.transform.SetParent(parent.transform,false);
                host.Root.transform.localScale=new Vector3(-2,3,4);
                Need(HomePlayerMovementPolicy.ResolveMoveSpeed(-2)==1 && HomePlayerMovementPolicy.ResolveMoveSpeed(float.NaN)==1
                    && HomePlayerMovementPolicy.ResolveMoveSpeed(2)==2,"Original player speed policy preserves fallback and positive input");
                Need(!host.Move.BeginMove(null).IsAccepted,"Original local movement rejects an absent waypoint request");
                var request=new HomeActorMoveRequest { Waypoints=new List<Vector3> { new Vector3(1,0,8),new Vector3(1,1,9) },RouteMoveSpeed=2 };
                var started=host.BeginMove(request);
                Need(started.IsAccepted && started.RequestId>0,"Original local movement allocates a request");
                var busy=host.Move.BeginMove(request);
                Need(!busy.IsAccepted && busy.FailureReason==HomeFailureReason.ActorBusy,"Active movement rejects overlapping requests");
                Need(host.PollMove(started.RequestId+100).FailureReason==HomeFailureReason.NavigationAborted,"Stale movement id is rejected without consuming the active request");
                Need(host.PollMove(started.RequestId).State==HomeAsyncRequestState.Running
                    && host.Root.transform.localPosition==new Vector3(.5f,0,8),"Movement advances XY using the playable delta and retains target Z");
                Need(host.Root.transform.localScale==new Vector3(2,3,4),"Movement facing preserves the authored scale magnitude and other axes");
                Need(host.PollMove(started.RequestId).State==HomeAsyncRequestState.Running
                    && host.Root.transform.localPosition==new Vector3(1,.5f,9),"Original poll may start the next waypoint in the same call");
                Need(host.PollMove(started.RequestId).State==HomeAsyncRequestState.Success
                    && host.Root.transform.localPosition==new Vector3(1,1,9),"Local waypoint sequence completes at the exact target");
                services.Clock.Delta=-1;
                var next=host.BeginMove(new HomeActorMoveRequest { Waypoints=new List<Vector3> { new Vector3(2,1,3) },RouteMoveSpeed=2 });
                Need(host.PollMove(next.RequestId).State==HomeAsyncRequestState.Running
                    && host.Root.transform.localPosition==new Vector3(1,1,3),"Negative delta does not move XY and preserves original Z assignment");
                host.AbortMove(next.RequestId+100);host.AbortMove(next.RequestId);
                Need(host.PollMove(next.RequestId).FailureReason==HomeFailureReason.NavigationAborted,"Matching abort removes the active movement request");
                var near=host.BeginMove(new HomeActorMoveRequest { Waypoints=new List<Vector3> { new Vector3(1.02f,1,7) },RouteMoveSpeed=1 });
                Need(host.PollMove(near.RequestId).State==HomeAsyncRequestState.Success
                    && host.Root.transform.localPosition==new Vector3(1.02f,1,7),"Original default stopping distance snaps a nearby target");
                Need(host.TrySnapToPos(new Vector3(-1,2,3)) && host.Root.transform.localPosition==new Vector3(-1,2,3)
                    && host.Root.transform.position!=new Vector3(-1,2,3),"Original actor snap uses its local coordinate contract");
                Need(host.Root.transform.localScale.x==-2,"Snap updates horizontal facing by the local X delta");
                host.SetDirection(HorizontalDir.Right);Need(host.Root.transform.localScale.x==2,"Explicit direction preserves scale magnitude");
                var cleanup=host.BeginMove(request);host.Move.Cleanup();
                Need(host.PollMove(cleanup.RequestId).FailureReason==HomeFailureReason.NavigationAborted,"Movement cleanup retires pending requests");
            }
        } finally { Object.DestroyImmediate(parent); }
    }
    static void CheckTravel(HomeActorGraphCatalog catalog,HomeRuntimeBindingSnapshot snapshot,HomeActionBehaviourCatalog behaviourCatalog)
    {
        Need(snapshot.TryGetSpaceRouteNode("outdoor_ground","player_init",out var start),"Actual initial outdoor route exists in the original ground");
        var services=new Services();services.Cache.Snapshot=snapshot;
        using(var host=new Host()) {
            var board=new HomeActorBlackboard { ActorId=host.ActorId,ActorType=host.ActorType,BindingProfile=host.BindingProfile,
                BehaviourCatalog=behaviourCatalog,CurrentSpaceId="outdoor_ground",CurrentRouteNodeId="player_init",IsFirstBehaviourPending=false };
            host.Root.transform.localPosition=start.WorldPosition;host.Bind(services,board,catalog);services.Registry.RegisterHost(host);
            var orchestrator=new HomeBehaviourGraphOrchestrator((HomeDecisionGraph)catalog.Load(catalog.PlayerDecisionGraphKey),board,services,
                proxy=>(HomeActionGraph)catalog.Load(proxy.AssetGuid));
            try {
                Need(orchestrator.Start(),"Normal original decision starts from actual outdoor ground");
                for(int i=0;i<3000 && !services.Events.Any(value=>value.EventName=="Quilt" && value.BoolParam);i++) {
                    orchestrator.Tick();services.Clock.Seconds+=services.Clock.Delta;
                }
                Need(services.Events.Any(value=>value.EventName=="Quilt" && value.BoolParam),"Original normal-entry decision walks into the house and reaches Sleep; behaviour="+
                    board.SelectedBehaviourId+", phase="+orchestrator.Phase+", channels="+host.ChannelBegins+"/"+host.ChannelSuccesses+
                    ", lastFailure="+board.LastFailureInfo+", channelsInSnapshot="+string.Join(",",snapshot.Channels.Select(value=>value.ChannelId)));
                Need(host.ChannelSuccesses>=2 && host.LocalMoveBegins>0,"Original entrance and ladder graphs execute their actual local movement runtime");
                Need(host.ChannelBegins==host.ChannelSuccesses && host.GraphLoads==host.GraphReleases,"Completed original channel requests release their graph handles");
                Need(snapshot.TryResolvePointWorldPosition(board.SelectedTargetSpaceId,"bed_sleep","Bed",out var bedPosition)
                    && (host.Root.transform.localPosition-bedPosition).sqrMagnitude<.000001f,"Real normal-entry graph reaches the authored bed sleep pose");
                orchestrator.Abort();
                Need(!services.Navigation.IsRunning(host.ActorId,host.ActorType) && host.Alpha==1,"Normal-entry abort clears navigation and restores presentation");
            } finally { orchestrator.Stop(); }
        }
        services=new Services();services.Cache.Snapshot=snapshot;
        using(var host=new Host()) {
            var board=new HomeActorBlackboard { ActorId=host.ActorId,ActorType=host.ActorType,BindingProfile=host.BindingProfile,
                BehaviourCatalog=behaviourCatalog,CurrentSpaceId="outdoor_ground",CurrentRouteNodeId="player_init",IsFirstBehaviourPending=false };
            host.Root.transform.localPosition=start.WorldPosition;host.Bind(services,board,catalog);services.Registry.RegisterHost(host);
            var orchestrator=new HomeBehaviourGraphOrchestrator((HomeDecisionGraph)catalog.Load(catalog.PlayerDecisionGraphKey),board,services,
                proxy=>(HomeActionGraph)catalog.Load(proxy.AssetGuid));
            try {
                orchestrator.Start();
                for(int i=0;i<3000 && host.LastChannelId==0;i++) { orchestrator.Tick();services.Clock.Seconds+=services.Clock.Delta; }
                Need(host.LastChannelId>0,"Original normal navigation starts a real entrance action request");
                orchestrator.Tick();services.Clock.Seconds+=services.Clock.Delta;
                orchestrator.Abort();
                Need(host.PollChannelAction(host.LastChannelId).FailureReason==HomeFailureReason.NavigationAborted,"Parent graph abort cancels its nested original channel graph");
                Need(host.GraphLoads==host.GraphReleases && host.GraphLoads>0,"Interrupted channel graph releases its original resource handle once");
                Need(host.Alpha==1 && !services.Navigation.IsRunning(host.ActorId,host.ActorType),"Interrupted channel rolls back fades and leaves no active navigation");
            } finally { orchestrator.Stop(); }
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
        foreach(var item in input.items.Where(value=>value.group=="Ground" || value.group=="HouseOutside" || value.group=="Bed")) {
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
            host.Bind(services,board,catalog);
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
                CheckTravel(catalog,services.Cache.Snapshot,behaviourCatalog);
            } finally { orchestrator.Stop();Object.DestroyImmediate(behaviourCatalog);foreach(var root in roots) if(root) Object.DestroyImmediate(root); }
        }
    }
}
