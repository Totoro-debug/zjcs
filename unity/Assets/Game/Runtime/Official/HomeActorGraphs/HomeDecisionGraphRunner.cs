// Current official Home graph runtime; see the source manifest.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.Serialization;
using Newtonsoft.Json;
using Object = UnityEngine.Object;
using Random = UnityEngine.Random;
using System.Diagnostics;
using Debug = UnityEngine.Debug;
using Zjcs.Official.NodeGraph;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeNavigation;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEnvironmentTime;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using ActionEventData = Zjcs.Official.HomeFurniture.ActionEventData;
using BehaviourActTiming = Zjcs.Official.HomeModelEnvironment.BehaviourActTiming;
namespace Zjcs.Official.HomeActorGraphs
{
using NodeGraph = Zjcs.Official.NodeGraph.NodeGraph;
public sealed class HomeDecisionGraphRunner : HomeBaseGraphRunner<HomeDecisionGraph>
{
	public HomeDecisionGraphRunner(HomeDecisionGraph graph, HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, HomeGraphNodeRuntimeStateStore runtimeStateStore)
		: base(graph, HomeGraphExecutionContext.CreateDecisionContext(blackboard, serviceCenter, runtimeStateStore), serviceCenter.HomeEnvironmentManager)
	{
	}

	protected override void OnAfterStartReset()
	{
		mContext.Blackboard.ClearDecisionRoundTemporaryState();
	}

	protected override HomeGraphNodeBase GetRootNode()
	{
		return mGraph.RootNode;
	}
}
}
