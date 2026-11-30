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
[CreateNodeMenu("行为节点/移动到已选目标")]
[NodeTint("#2D8F5B")]
[NodeWidth(280)]
public sealed class ActionMoveToSelectedTargetNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public float MoveSpeed;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		HomeActorBlackboard blackboard = context.Blackboard;
		IHomeBehaviourServiceCenter serviceCenter = context.ServiceCenter;
		if (!state.IsNavigatorStarted)
		{
			if (string.IsNullOrEmpty(blackboard.SelectedTargetSpaceId) || string.IsNullOrEmpty(blackboard.SelectedTargetUnitId) || string.IsNullOrEmpty(blackboard.SelectedTargetPointId))
			{

				Debug.LogError("Official ActionMoveToSelectedTargetNode.Tick");
				return Fail(context, HomeFailureReason.LostTargetPoint, "ActionMoveToSelectedTarget: SelectedTarget UnitPoint 不完整。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
			}
			HomeNavigatorStartArgs args = new HomeNavigatorStartArgs(blackboard.ActorId, blackboard.ActorType, blackboard.CurrentSpaceId, blackboard.CurrentUnitId, blackboard.CurrentPointId, blackboard.CurrentRouteNodeId, blackboard.HasCurrentTemporaryRouteEdgePosition, blackboard.CurrentTemporaryRouteEdgePosition, blackboard.SelectedTargetSpaceId, blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId, (MoveSpeed <= 0f) ? 1f : MoveSpeed);
			if (!serviceCenter.NavigatorService.StartUnitPointNavigation(args, out var failureReason))
			{
				return Fail(context, (failureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : failureReason, "ActionMoveToSelectedTarget 启动导航失败。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
			}
			if (!serviceCenter.NavigatorService.IsRunning(blackboard.ActorId, blackboard.ActorType))
			{
				ActionNodeRuntimeUtility.WriteStableSelectionToBlackboard(blackboard);
				ActionNodeRuntimeUtility.ClearState(context, NodeId);
				return HomeGraphNodeStatus.Success;
			}
			state.IsNavigatorStarted = true;
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		float playableDeltaTime = serviceCenter.HomeEnvironmentManager.PlayableDeltaTime;
		HomeNavigatorTickResult homeNavigatorTickResult = serviceCenter.NavigatorService.Tick(blackboard.ActorId, blackboard.ActorType, playableDeltaTime);
		EHomeNavigatorState state2 = homeNavigatorTickResult.State;
		if (state2 == EHomeNavigatorState.MovingOnRoute || state2 == EHomeNavigatorState.TraversingChannel)
		{
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		ActionNodeRuntimeUtility.ClearState(context, NodeId);
		if (homeNavigatorTickResult.State == EHomeNavigatorState.Success)
		{
			ActionNodeRuntimeUtility.WriteStableSelectionToBlackboard(blackboard);
			return HomeGraphNodeStatus.Success;
		}
		return Fail(context, HomeFailureReason.NavigationAborted, "ActionMoveToSelectedTarget 导航失败。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
	}
}
}
