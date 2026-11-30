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
[CreateNodeMenu("行为节点/选择目标")]
[NodeTint("#2D8F5B")]
[NodeWidth(340)]
public sealed class DecisionSelectTargetNode : HomeDecisionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Input;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeActorBlackboard blackboard = context.Blackboard;
		if (blackboard.SelectedActionGraphProxy != null && !string.IsNullOrEmpty(blackboard.SelectedActionGraphProxy.AssetGuid))
		{
			return HomeGraphNodeStatus.Success;
		}
		HomeServiceResult<HomeTargetQueryResult> homeServiceResult = context.Snapshot.SelectReachableUnitPoint(blackboard.SelectedBehaviourId, blackboard);
		if (!homeServiceResult.IsSuccess)
		{
			homeServiceResult = context.Snapshot.SelectUnitPoint(blackboard.SelectedBehaviourId);
		}
		if (!homeServiceResult.IsSuccess)
		{
			return Fail(context, (homeServiceResult.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeServiceResult.FailureReason, "DecisionSelectTarget 未找到可用目标。 Behaviour:" + blackboard.SelectedBehaviourId);
		}
		HomeTargetQueryResult value = homeServiceResult.Value;
		blackboard.SelectedTargetUnitId = value.UnitId;
		blackboard.SelectedTargetPointId = value.PointId;
		blackboard.SelectedTargetSpaceId = value.SpaceId;
		blackboard.SelectedActionGraphProxy = value.ActionGraphProxy;
		return HomeGraphNodeStatus.Success;
	}
}
}
