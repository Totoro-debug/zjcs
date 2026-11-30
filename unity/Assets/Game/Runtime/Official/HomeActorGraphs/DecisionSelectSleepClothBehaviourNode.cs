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
[CreateNodeMenu("行为节点/选择睡衣行为")]
[NodeTint("#2D8F5B")]
[NodeWidth(380)]
public sealed class DecisionSelectSleepClothBehaviourNode : HomeDecisionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Input;

	public string SleepClothBehaviourId;

	public AssetGuidProxy<ScriptableObject> SleepClothActionGraphProxy;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host) || !(host is IHomeActorSleepExecutionHost homeActorSleepExecutionHost))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "DecisionSelectSleepClothBehaviour 无法获取执行宿主。");
		}
		bool flag = homeActorSleepExecutionHost.NeedWearSleepCloth();
		bool flag2 = homeActorSleepExecutionHost.IsWearingSleepCloth();
		if (flag == flag2)
		{
			return HomeGraphNodeStatus.Failure;
		}
		return TryWritePlan(context, SleepClothBehaviourId, SleepClothActionGraphProxy);
	}

	private HomeGraphNodeStatus TryWritePlan(HomeGraphExecutionContext context, string behaviourId, AssetGuidProxy<ScriptableObject> actionGraphProxy)
	{
		if (string.IsNullOrEmpty(behaviourId))
		{
			return Fail(context, HomeFailureReason.RequestError, "DecisionSelectSleepClothBehaviour BehaviourId 为空。");
		}
		HomeServiceResult<HomeTargetQueryResult> homeServiceResult = context.Snapshot.SelectReachableUnitPoint(behaviourId, context.Blackboard);
		if (!homeServiceResult.IsSuccess)
		{
			return Fail(context, (homeServiceResult.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeServiceResult.FailureReason, "DecisionSelectSleepClothBehaviour 未找到可用目标。 Behaviour:" + behaviourId);
		}
		HomeTargetQueryResult value = homeServiceResult.Value;
		HomeActorBlackboard blackboard = context.Blackboard;
		blackboard.SelectedBehaviourId = behaviourId;
		blackboard.SelectedTargetUnitId = value.UnitId;
		blackboard.SelectedTargetPointId = value.PointId;
		blackboard.SelectedTargetSpaceId = value.SpaceId;
		blackboard.SelectedActionGraphProxy = (IsValidActionGraphProxy(actionGraphProxy) ? actionGraphProxy : value.ActionGraphProxy);
		blackboard.SelectedSegmentId = "ChangeSleepClothes";
		blackboard.SelectedFrequencySegmentKey = string.Empty;
		blackboard.SelectedFrequencyDay = 0;
		return HomeGraphNodeStatus.Success;
	}

	private static bool IsValidActionGraphProxy(AssetGuidProxy<ScriptableObject> actionGraphProxy)
	{
		if (actionGraphProxy != null)
		{
			return !string.IsNullOrEmpty(actionGraphProxy.AssetGuid);
		}
		return false;
	}
}
}
