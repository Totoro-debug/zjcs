using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using UnityEditor;
using UnityEngine;
using Newtonsoft.Json.Linq;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeNavigation;
using HomeSlotEntityData = Zjcs.Official.HomeEntityRuntime.HomeSlotEntityData;
using Zjcs.Official.HomeUI;
using Object = UnityEngine.Object;

public static class HomeNavigationValidation
{
    sealed class Actor : IHomeNavigatorActorState
    {
        public long ActorId => 10001;
        public HomeCharacterType ActorType => HomeCharacterType.Player;
        public string CurrentSpaceId { get; set; } = "A";
        public string CurrentUnitId { get; set; } = "";
        public string CurrentPointId { get; set; } = "";
        public string CurrentRouteNodeId { get; set; } = "r0";
        public bool HasCurrentTemporaryRouteEdgePosition { get; set; }
        public HomeTemporaryRouteEdgePosition CurrentTemporaryRouteEdgePosition { get; set; }
    }
    sealed class Source : IHomeEntityManager, IHomeEntityDataAgent
    {
        public readonly List<HomeEntityData> Data = new List<HomeEntityData>();
        public IHomeEntityDataAgent EntityDataAgent => this;
        public void GetDatas<T>(List<T> target) where T : HomeEntityData
        { foreach (var value in Data) if (value is T typed) target.Add(typed); }
    }
    sealed class NavigationHost : IHomeActorNavigationExecutionHost, IDisposable
    {
        public readonly GameObject Root=new GameObject("IsolatedNavigationHost");
        public readonly List<string> Events=new List<string>();
        public readonly List<int> Sorting=new List<int>();
        public HomeActorChannelActionRequest Request;
        public HomeAsyncRequestStatus Status=new HomeAsyncRequestStatus(HomeAsyncRequestState.Running);
        public bool RejectChannel;
        public int RequestId=7, Polls, Aborts, Snaps;
        public long ActorId=>10001;
        public HomeCharacterType ActorType=>HomeCharacterType.Player;
        public EHomeActorBindingProfile BindingProfile=>EHomeActorBindingProfile.Ground;
        public string MoveAnim=>"fixture_walk";
        public bool TrySnapToPos(Vector3 position) { Root.transform.position=position; Snaps++; Events.Add("position"); return true; }
        public bool TryPlayAnimation(string trigger) { Events.Add("animation:"+trigger); return true; }
        public bool TryApplyRenderState(HomeActorRenderState state) { Sorting.Add(state.SortingOrder); Events.Add("sorting:"+state.SortingOrder); return true; }
        public HomeAsyncRequestStartResult BeginChannelAction(HomeActorChannelActionRequest request)
        {
            Request=request; Events.Add("begin");
            return RejectChannel ? HomeAsyncRequestStartResult.Rejected(HomeFailureReason.ActorBusy) : HomeAsyncRequestStartResult.Accepted(RequestId);
        }
        public HomeAsyncRequestStatus PollChannelAction(int requestId) { if(requestId!=RequestId) throw new Exception("Incorrect channel request id"); Polls++; return Status; }
        public void AbortChannelAction(int requestId) { if(requestId!=RequestId) throw new Exception("Incorrect abort request id"); Aborts++; }
        public void Dispose() { Object.DestroyImmediate(Root); }
    }
    static int checks;
    [Serializable] sealed class NativeInput { public NativeBinding[] items; }
    [Serializable] sealed class NativeBinding { public string group, kind, fields; public Pose[] chain; }
    [Serializable] sealed class Pose { public Vector3 position, scale; public Quaternion rotation; }
    static readonly List<string> errors = new List<string>();
    static void Need(bool condition, string message)
    { if (!condition) throw new Exception(message); checks++; }
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors.Add(message); }
    public static void Run()
    {
        int exit = 0;
        Application.logMessageReceived += OnLog;
        try {
            CheckPaths(); CheckSelection(); CheckRunner(); CheckNativeBindings();
            Need(errors.Count == 0, "Unexpected diagnostics: " + string.Join("; ", errors));
            Debug.Log("HOME_NAVIGATION_PASSED: " + checks);
        } catch (Exception error) { Debug.LogException(error); exit = 1; }
        finally { Application.logMessageReceived -= OnLog; }
        EditorApplication.Exit(exit);
    }
    static HomeRuntimeSpaceNavigationGraph Graph(string space)
    {
        var graph = new HomeRuntimeSpaceNavigationGraph { SpaceId = space };
        for (int i = 0; i < 4; i++) {
            graph.Nodes.Add(new HomeRuntimeSpaceNavigationNode { NodeIndex=i, SpaceId=space,
                NodeKind=EHomeSpaceRouteEndpointKind.RouteNode, RouteNodeId="r"+i, WorldPosition=new Vector3(i,0,0) });
            graph.RouteNodeIndexMap.Add("r"+i,i); graph.Adjacency.Add(i,new List<int>());
        }
        Edge(graph,0,1,1); Edge(graph,1,2,1); Edge(graph,0,2,10); Edge(graph,2,3,1);
        Edge(graph,1,0,1); Edge(graph,2,1,1); Edge(graph,3,2,1);
        graph.UnitPointIndexMap.Add(new HomeUnitPointKey("unit","point"),3);
        return graph;
    }
    static void Edge(HomeRuntimeSpaceNavigationGraph graph, int from, int to, float cost)
    {
        int index=graph.Edges.Count;
        graph.Edges.Add(new HomeRuntimeSpaceNavigationEdge { EdgeIndex=index, FromNodeIndex=from,
            ToNodeIndex=to, Cost=cost, SourceDefinitionIndex=index });
        graph.Adjacency[from].Add(index);
    }
    static HomeRuntimeBindingSnapshot Snapshot(params HomeRuntimeSpaceNavigationGraph[] graphs)
    {
        var snapshot = new HomeRuntimeBindingSnapshot();
        foreach(var graph in graphs) snapshot.Spaces.Add(new HomeSpaceBindingData { SpaceId=graph.SpaceId,
            RuntimeRoute=new HomeRuntimeSpaceRoute { SpaceId=graph.SpaceId, NavigationGraph=graph } });
        return snapshot;
    }
    static HomeNavigatorStartArgs Args(string from="A", string route="r0", string target="A",
        bool temporary=false, HomeTemporaryRouteEdgePosition position=default)
        => new HomeNavigatorStartArgs(10001,HomeCharacterType.Player,from,"","",route,temporary,position,target,"unit","point",1);
    static void CheckPaths()
    {
        var graph=Graph("A"); var snapshot=Snapshot(graph);
        Need(HomeNavigatorPlanner.TryBuildGraphNodePath(graph,0,3,out var path,out var failure)
            && failure==HomeFailureReason.None && path.TotalCost==3 && path.NodeIndices.SequenceEqual(new[]{0,1,2,3}),"Weighted shortest path uses graph costs");
        Need(path.Waypoints.SequenceEqual(graph.Nodes.Select(value=>value.WorldPosition)),"Path retains all original world positions");
        Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(),out var plan,out failure)
            && plan.Steps.Count==1 && plan.Steps[0].Move.TargetUnitId=="unit" && plan.Steps[0].Move.TargetPointId=="point", "Target plan preserves semantic destination");
        Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(route:"r3"),out plan,out failure) && plan.Steps.Count==0,"Current target has empty successful plan");
        Need(!HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(route:"absent"),out plan,out failure) && failure==HomeFailureReason.RequestError,"Missing start reports request error");
        Need(!HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(target:"absent"),out plan,out failure) && failure==HomeFailureReason.TargetInvalid,"Missing destination reports target invalid");
        var temp = new HomeTemporaryRouteEdgePosition { SpaceId="A",EndpointA="r0",EndpointB="r1",WorldPosition=new Vector3(.75f,0,0) };
        Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(route:"absent",temporary:true,position:temp),out plan,out failure)
            && plan.Steps[0].Move.FromGraphNodeIndex==1 && plan.Steps[0].Move.TotalCost==2.25f,"Mid-edge restart chooses cheaper endpoint before resolving the stale start");
        Need(plan.Steps[0].Move.GraphNodePathWaypointOffset==1 && plan.Steps[0].Move.Waypoints[0]==temp.WorldPosition,"Mid-edge prefix preserves position and node offset");
        temp.EndpointB="r3";
        Need(!HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(route:"absent",temporary:true,position:temp),out plan,out failure)
            && failure==HomeFailureReason.RequestError,"Temporary position requires an explicit route edge");
        temp.EndpointB="r1"; temp.WorldPosition=new Vector3(.5f,0,0);
        var equal=Graph("tie"); Edge(equal,0,3,1); Edge(equal,1,3,1);
        var tie=HomeNavigatorPlanner.BuildSameSpaceTemporaryRouteEdgeStartPlan(equal,temp,0,1,3,"unit","point");
        Need(tie.Steps[0].Move.FromGraphNodeIndex==0,"Equal cost temporary candidates preserve endpoint A");
        graph.Adjacency[0].Add(999);
        Need(!HomeNavigatorPlanner.TryBuildGraphNodePath(graph,0,3,out path,out failure) && failure==HomeFailureReason.PlanFailed,"Invalid adjacency fails deterministically");
        graph.Adjacency[0].Remove(999);
        var invalid=graph.Edges[0]; invalid.Cost=0; graph.Edges[0]=invalid;
        Need(!HomeNavigatorPlanner.TryBuildGraphNodePath(graph,0,3,out path,out failure) && failure==HomeFailureReason.PlanFailed,"Zero route cost is rejected");
        invalid.Cost=float.NaN; graph.Edges[0]=invalid;
        Need(!HomeNavigatorPlanner.TryBuildGraphNodePath(graph,0,3,out path,out failure),"NaN route cost is rejected");
        graph=Graph("A"); graph.Adjacency[0].Clear();
        Need(!HomeNavigatorPlanner.TryBuildGraphNodePath(graph,0,3,out path,out failure) && failure==HomeFailureReason.PlanFailed,"Disconnected target fails");
        Need(!HomeNavigatorPlanner.TryBuildGraphNodePath(graph,-1,3,out path,out failure) && failure==HomeFailureReason.RequestError,"Out of bounds start fails");
        var a=Graph("A"); var b=Graph("B"); var c=Graph("C"); snapshot=Snapshot(a,b,c);
        var ab=new HomeRuntimeChannelLink { ChannelId="ab",FromSpaceId="A",ToSpaceId="B",FromGraphNodeIndex=1,ToGraphNodeIndex=0 };
        var bc=new HomeRuntimeChannelLink { ChannelId="bc",FromSpaceId="B",ToSpaceId="C",FromGraphNodeIndex=2,ToGraphNodeIndex=1 };
        snapshot.Channels.Add(new HomeChannelBindingData { RuntimeAToB=ab });
        snapshot.Channels.Add(new HomeChannelBindingData { RuntimeAToB=bc });
        Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(target:"C"),out plan,out failure) && plan.Steps.Count==5,"Cross-space plan includes approach, channels, intermediate and final moves");
        Need(ReferenceEquals(plan.Steps[1].Traverse.ChannelLink,ab) && ReferenceEquals(plan.Steps[3].Traverse.ChannelLink,bc)
            && plan.Steps[2].Move.SpaceId=="B" && plan.Steps[4].Move.TargetPointId=="point","Cross-space plan keeps original links and destination");
        Need(!HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(from:"C",target:"A"),out plan,out failure) && failure==HomeFailureReason.PlanFailed,"One-way channels do not create a reverse path");
        temp=new HomeTemporaryRouteEdgePosition { SpaceId="A",EndpointA="r0",EndpointB="r1",WorldPosition=new Vector3(.75f,0,0) };
        Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(target:"C",temporary:true,position:temp),out plan,out failure)
            && plan.Steps[0].Move.FromGraphNodeIndex==1 && plan.Steps[0].Move.GraphNodePathWaypointOffset==1
            && plan.Steps[1].StepKind==EHomeNavigatorStepKind.TraverseChannel,"Mid-edge cross-space plan prefixes a move before the channel");
        var ac=new HomeRuntimeChannelLink { ChannelId="ac",FromSpaceId="A",ToSpaceId="C",FromGraphNodeIndex=0,ToGraphNodeIndex=3 };
        snapshot.Channels.Add(new HomeChannelBindingData { RuntimeAToB=ac });
        Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot,Args(target:"C"),out plan,out failure) && plan.Steps.Count==1
            && ReferenceEquals(plan.Steps[0].Traverse.ChannelLink,ac),"Channel search selects the fewest traversals");
    }
    static void CheckSelection()
    {
        var graph=Graph("A"); var snapshot=Snapshot(graph);
        var proxy=JsonUtility.FromJson<AssetGuidProxy<ScriptableObject>>("{\"mAssetGuid\":\"0123456789abcdef0123456789abcdef\"}");
        foreach(string unit in new[]{"unreachable","unit"}) {
            snapshot.UnitBindings.Add(new HomeUnitBindingData { UnitInstanceId=unit, SpaceId="A",
                UnitDefinition=new HomeUnitDefinitionData { PointDefinitions=new List<HomePointDefinition> {
                    new HomePointDefinition { PointId="point",BehaviourActionBindings=new List<HomePointBehaviourActionBinding> {
                        new HomePointBehaviourActionBinding { BehaviourId="Sleep",ActionGraphProxy=proxy } } } } } });
            snapshot.UnitEffectiveSpaceIdIndex.Add(unit,"A");
        }
        var actor=new Actor();
        Need(snapshot.SelectUnitPoint("Sleep").Value.UnitId=="unreachable","Unrestricted query returns first authored point");
        var selected=snapshot.SelectReachableUnitPoint("Sleep",actor);
        Need(selected.IsSuccess && selected.Value.UnitId=="unit" && ReferenceEquals(selected.Value.ActionGraphProxy,proxy),"Reachable query skips blocked candidate and retains original graph descriptor");
        Need(snapshot.SelectUnitPoint("sleep").FailureReason==HomeFailureReason.NoCandidateUnit,"Behaviour matching remains ordinal");
        actor.CurrentRouteNodeId="absent";
        Need(snapshot.SelectReachableUnitPoint("Sleep",actor).FailureReason==HomeFailureReason.PlanFailed,"Existing but unreachable behavior reports plan failure");
        Need(snapshot.SelectReachableUnitPoint("absent",actor).FailureReason==HomeFailureReason.NoCandidateUnit,"Absent behavior reports no candidate");
        var port=new HomeSchedulePointSelection(snapshot);
        var direct=new Zjcs.Official.HomeActorSchedule.HomeActionBehaviourDefinition { DirectActionGraphProxy=proxy };
        Need(direct.TryGetDirectActionGraphProxy(out var shared) && ReferenceEquals(shared,selected.Value.ActionGraphProxy),
            "Catalog and furniture point share the same original action graph descriptor without copying");
        Need(port.SelectUnitPoint("Sleep") && !port.SelectReachableUnitPoint("Sleep",actor),"Schedule adapter uses complete queries");
        actor.CurrentRouteNodeId="r0";
        Need(port.SelectReachableUnitPoint("Sleep",actor),"Schedule adapter follows live actor position");
        bool rejected=false; try { port.SelectReachableUnitPoint("Sleep",new object()); } catch(ArgumentException) { rejected=true; }
        Need(rejected,"Missing actor navigation binding is rejected");
    }
    static void CheckRunner()
    {
        var graph=Graph("A"); var snapshot=Snapshot(graph);
        foreach(var node in graph.Nodes) node.Sorting=new HomeSortingDefinition { SortingLayerName="fixture_layer",SortingOrder=node.NodeIndex };
        using(var host=new NavigationHost()) {
            var runner=new HomeNavigatorRunner(host,snapshot,1);
            Need(runner.GetState()==EHomeNavigatorState.Idle && runner.StartUnitPoint(Args(),out var failure),"Original runner starts idle and accepts a route");
            Need(host.Events.SequenceEqual(new[]{"sorting:0"}),"Entry route sorting is applied before first movement tick");
            Need(!runner.StartUnitPoint(Args(),out failure) && failure==HomeFailureReason.ActorBusy,"Running actor rejects a second navigation request");
            Need(runner.Tick(0,out failure)==EHomeNavigatorState.MovingOnRoute && host.Snaps==0
                && host.Events.Last()=="animation:fixture_walk","Zero delta triggers walk once without moving");
            runner.Tick(.5f,out failure);
            Need(host.Root.transform.position==new Vector3(.5f,0,0) && host.Sorting.SequenceEqual(new[]{0}),"Movement interpolates actual transform by speed and elapsed time");
            runner.Tick(1.75f,out failure);
            Need(host.Root.transform.position==new Vector3(2.25f,0,0) && host.Sorting.SequenceEqual(new[]{0,1,2}),"One tick crosses multiple waypoints and applies sorting in order");
            Need(host.Events.Count(value=>value.StartsWith("animation:"))==1,"Walking is triggered once per move step");
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.Success && host.Root.transform.position==new Vector3(3,0,0)
                && host.Sorting.SequenceEqual(new[]{0,1,2,3}),"Navigation finishes at the actual final world position");
            int count=host.Events.Count;
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.Success && host.Events.Count==count,"Terminal runner performs no extra movement or animation");
            runner.Abort(); Need(runner.GetState()==EHomeNavigatorState.Idle && host.Aborts==0,"Route abort resets state without inventing a channel request");
            Need(new HomeNavigatorRunner(host,snapshot,0).StartUnitPoint(Args(),out failure)==false
                && failure==HomeFailureReason.RequestError,"Nonpositive speed is rejected");
            count=host.Events.Count;
            Need(runner.StartUnitPoint(Args(route:"r3"),out failure) && runner.GetState()==EHomeNavigatorState.Success
                && host.Events.Count==count,"Already reached target produces no extra animation");
        }
        var a=Graph("A"); var b=Graph("B"); snapshot=Snapshot(a,b);
        var proxy=JsonUtility.FromJson<AssetGuidProxy<ScriptableObject>>("{\"mAssetGuid\":\"abcdef0123456789abcdef0123456789\"}");
        var link=new HomeRuntimeChannelLink { ChannelId="fixture_ladder",FromSpaceId="A",ToSpaceId="B",FromGraphNodeIndex=0,ToGraphNodeIndex=3,
            ExitRouteNodeWorldPosition=new Vector3(3,8,0),TraversalActionGraphProxy=proxy,
            EntrySorting=new HomeSortingDefinition { SortingLayerName="fixture_layer",SortingOrder=10 },
            ExitSorting=new HomeSortingDefinition { SortingLayerName="fixture_layer",SortingOrder=20 } };
        snapshot.Channels.Add(new HomeChannelBindingData { RuntimeAToB=link });
        using(var host=new NavigationHost()) {
            var runner=new HomeNavigatorRunner(host,snapshot,1);
            Need(runner.StartUnitPoint(Args(target:"B"),out var failure) && runner.GetState()==EHomeNavigatorState.TraversingChannel,"Channel step starts the original async action request");
            Need(host.Request.ActorId==host.ActorId && host.Request.ActorType==host.ActorType
                && ReferenceEquals(host.Request.ActionGraphProxy,proxy) && host.Request.ExitRouteNodeWorldPosition==link.ExitRouteNodeWorldPosition,"Channel request retains actor identity, action graph and exit position");
            Need(host.Events.SequenceEqual(new[]{"begin","sorting:10"}),"Channel action starts before entry sorting callback");
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.TraversingChannel && host.Polls==1 && host.Snaps==0,"Running channel waits for its action graph without moving the actor itself");
            host.Status=new HomeAsyncRequestStatus(HomeAsyncRequestState.Success);
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.Success && host.Sorting.SequenceEqual(new[]{10,20}) && host.Snaps==0,"Channel completion applies exit sorting; action graph owns the pose");
            Need(runner.StartUnitPoint(Args(target:"B"),out failure),"Finished runner accepts another request");
            runner.Abort(); runner.Abort();
            Need(host.Aborts==1 && runner.GetState()==EHomeNavigatorState.Idle,"Channel abort cancels the pending request exactly once");
            int polls=host.Polls; runner.Tick(1,out failure);
            Need(host.Polls==polls,"Aborted runner stops polling the old request");
        }
        using(var host=new NavigationHost { RejectChannel=true }) {
            var runner=new HomeNavigatorRunner(host,snapshot,1);
            Need(runner.StartUnitPoint(Args(target:"B"),out var failure)
                && runner.Tick(1,out failure)==EHomeNavigatorState.Failure && failure==HomeFailureReason.PlanFailed,"Channel rejection preserves the original deferred plan-failure result");
            Need(host.Sorting.Count==0 && host.Polls==0,"Rejected channel applies no entry sorting and is never polled");
        }
        using(var host=new NavigationHost()) {
            var runner=new HomeNavigatorRunner(host,snapshot,1);
            runner.StartUnitPoint(Args(target:"B"),out var failure);
            host.Status=new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure,HomeFailureReason.LostTargetPoint);
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.Failure && failure==HomeFailureReason.LostTargetPoint,"Channel action propagates an explicit failure reason");
            runner.StartUnitPoint(Args(target:"B"),out failure);
            host.Status=new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure);
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.Failure && failure==HomeFailureReason.PlanFailed,"Unspecified channel failure uses the original fallback");
        }
        using(var host=new NavigationHost { RequestId=0 }) {
            var runner=new HomeNavigatorRunner(host,snapshot,1);
            runner.StartUnitPoint(Args(target:"B"),out var failure);
            Need(runner.Tick(1,out failure)==EHomeNavigatorState.Failure && failure==HomeFailureReason.PlanFailed && host.Polls==0,"Invalid accepted request id fails without polling");
        }
    }
    static void CheckNativeBindings()
    {
        var graphAsset=Resources.Load<TextAsset>("Home/ActorGraphs/catalog");
        Need(graphAsset,"Current original actor graph data is loaded through actual Unity Resources");
        var graphData=JObject.Parse(graphAsset.text);
        var graphMap=(JObject)graphData["graphs"];
        Need(graphMap.Properties().Count()==68 && graphMap.Properties().Sum(value=>((JArray)value.Value["nodes"]).Count)==740,
            "Complete current actor graph catalog retains its action and player decision nodes");
        var sleepNodes=(JArray)graphMap["644e73801dfadc744926ef38a82cb1ce"]["nodes"];
        var quilt=sleepNodes.OfType<JObject>().Where(node=>(string)node["node_type"]=="ActionEventNode"
            && (string)node["fields"]["EventName"]=="Quilt").ToArray();
        Need(sleepNodes.Count==25 && quilt.Length==2 && (int)quilt[0]["fields"]["BoolParam"]==1
            && (int)quilt[1]["fields"]["BoolParam"]==0,"Actual Sleep graph retains both quilt transitions and full node topology");
        var temporaryRoots=new List<GameObject>();
        var main=new Source();
        var input=JsonUtility.FromJson<NativeInput>(File.ReadAllText(Environment.GetEnvironmentVariable("ZJCS_HOME_NAVIGATION_INPUT")));
        foreach(var item in input.items.Where(value=>value.group=="Ground" || value.group=="HouseOutside")) {
            Transform parent=null;
            for(int i=item.chain.Length-1;i>=0;i--) {
                var root=new GameObject("OriginalMainBindingTransform"); temporaryRoots.Add(root);
                root.transform.SetParent(parent,false); root.transform.localPosition=item.chain[i].position;
                root.transform.localRotation=item.chain[i].rotation; root.transform.localScale=item.chain[i].scale; parent=root.transform;
            }
            var component=(HomeEntityData)parent.gameObject.AddComponent(item.kind=="HomeBindingAuthoring" ? typeof(HomeBindingAuthoring) : typeof(HomeUnitSpaceOverrideData));
            JsonUtility.FromJsonOverwrite(item.fields,component); main.Data.Add(component);
        }
        try {
        var houses=AssetDatabase.FindAssets("t:Prefab",new[]{"Assets/Official/Home/House"})
            .Select(AssetDatabase.GUIDToAssetPath).Where(path=>path.EndsWith(".prefab") && path.Split('/').Last().StartsWith("House")).ToArray();
        Need(houses.Length==6,"All six current original houses are present");
        foreach(string path in houses) {
            var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(path);
            var source=new Source(); source.Data.AddRange(main.Data);
            source.Data.AddRange(prefab.GetComponentsInChildren<HomeEntityData>(true));
            var profiles=new Dictionary<EHomeActorBindingProfile,HomeRuntimeBindingSnapshot>();
            new HomeBindingCacheBuilder().BuildSnapshots(source,profiles);
            var snapshot=profiles[EHomeActorBindingProfile.Ground];
            Need(snapshot.Spaces.Count>0 && snapshot.UnitBindings.Count>0,"Original house authoring creates actual route and point caches: "+path);
            foreach(var channel in snapshot.Channels) foreach(var link in new[]{channel.RuntimeAToB,channel.RuntimeBToA}) {
                if(link==null) continue;
                var channelGraph=link.ResolveTraversalActionGraphProxy(HomeCharacterType.Player);
                Need(channelGraph!=null && channelGraph.IsValid && graphMap[channelGraph.AssetGuid]!=null,
                    "Original house channel resolves its actual player action graph: "+channel.ChannelId);
            }
            int supported=0;
            foreach(var unit in snapshot.UnitBindings) foreach(var point in unit.UnitDefinition.PointDefinitions)
                foreach(var binding in point.BehaviourActionBindings) if(point.TryGetActionGraphProxy(binding.BehaviourId,out var proxy)) {
                    var selected=snapshot.SelectUnitPoint(binding.BehaviourId);
                    Need(selected.IsSuccess && selected.Value.ActionGraphProxy.IsValid,"Actual house action GUID resolves: "+binding.BehaviourId);
                    var state=new Actor { CurrentSpaceId=snapshot.GetUnitEffectiveSpaceId(unit.UnitInstanceId),CurrentUnitId=unit.UnitInstanceId,
                        CurrentPointId=point.PointId,CurrentRouteNodeId="" };
                    Need(snapshot.SelectReachableUnitPoint(binding.BehaviourId,state).IsSuccess,"Actual house action point is reachable from itself");
                    supported++;
                }
            Need(supported>0,"Actual original house behavior bindings are populated");
            var room=prefab.GetComponentsInChildren<HomeSlotEntityData>(true).Single();
            var slot=room.FurnitureDict[EFurniture.Bed];
            var bedGroups=input.items.Where(value=>value.group.StartsWith("Bed")).GroupBy(value=>value.group).ToArray();
            Need(bedGroups.Length==7,"All seven actual bed authoring variants are available");
            foreach(var bedGroup in bedGroups) {
                var bedSource=new Source(); bedSource.Data.AddRange(source.Data);
                var bedParent=new GameObject("NativeBedSlotPose"); temporaryRoots.Add(bedParent);
                bedParent.transform.SetPositionAndRotation(slot.position,slot.rotation); bedParent.transform.localScale=slot.lossyScale;
                foreach(var item in bedGroup) {
                    Transform parent=bedParent.transform;
                    for(int i=item.chain.Length-1;i>=0;i--) {
                        var root=new GameObject("OriginalBedBindingTransform"); temporaryRoots.Add(root);
                        root.transform.SetParent(parent,false); root.transform.localPosition=item.chain[i].position;
                        root.transform.localRotation=item.chain[i].rotation; root.transform.localScale=item.chain[i].scale; parent=root.transform;
                    }
                    var authoring=parent.gameObject.AddComponent<HomeBindingAuthoring>();
                    JsonUtility.FromJsonOverwrite(item.fields,authoring); bedSource.Data.Add(authoring);
                }
                var bedProfiles=new Dictionary<EHomeActorBindingProfile,HomeRuntimeBindingSnapshot>();
                new HomeBindingCacheBuilder().BuildSnapshots(bedSource,bedProfiles);
                var bedSnapshot=bedProfiles[EHomeActorBindingProfile.Ground];
                var result=bedSnapshot.SelectUnitPoint("Sleep");
                Need(result.IsSuccess && result.Value.UnitId=="Bed" && result.Value.ActionGraphProxy.IsValid,
                    "Actual bed Sleep graph resolves in actual house: "+path+" / "+bedGroup.Key);
                var sleepGraph=graphMap[result.Value.ActionGraphProxy.AssetGuid];
                Need(sleepGraph!=null && (string)sleepGraph["graph_type"]=="HomeActionGraph"
                    && ((JArray)sleepGraph["nodes"]).OfType<JObject>().Any(node=>(string)node["node_type"]=="ActionWaitAndKeepNode"),
                    "Actual bed GUID resolves a complete original sustain graph: "+bedGroup.Key);
                var entry=bedSnapshot.Spaces.Single(value=>value.SpaceId=="indoor_1f").RuntimeRoute.NavigationGraph.RouteNodeIndexMap.Keys.First();
                var actor=new Actor { CurrentSpaceId="indoor_1f",CurrentRouteNodeId=entry };
                Need(bedSnapshot.SelectReachableUnitPoint("Sleep",actor).IsSuccess,"Original floor routes and channels reach actual bed: "+path+" / "+bedGroup.Key);
                var args=new HomeNavigatorStartArgs(actor.ActorId,actor.ActorType,actor.CurrentSpaceId,"","",entry,
                    result.Value.SpaceId,result.Value.UnitId,result.Value.PointId,1);
                Need(HomeNavigatorPlanner.TryBuildUnitPointPlan(bedSnapshot,args,out var bedPlan,out var failure)
                    && bedPlan.Steps.Count>0 && failure==HomeFailureReason.None,"Actual bed has executable original movement/channel plan");
            }
        }
        } finally { foreach(var root in temporaryRoots) if(root) Object.DestroyImmediate(root); }
    }
}
