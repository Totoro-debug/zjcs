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
[CreateNodeMenu("行为节点/移动到锚点")]
[NodeTint("#2D8F5B")]
[NodeWidth(290)]
public sealed class ActionMoveToAnchorNode : HomeActionNodeBase, IActionMoveNode
{
	private readonly List<Vector3> mCachedWaypoints = new List<Vector3>(1) { default };

	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[HomeReferenceSelector(HomeReferenceKind.AnchorId, true, false)]
	public string AnchorId;

	public float MoveSpeed = -1f;

	public float StopDistance = -1f;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			HomeActorBlackboard blackboard = context.Blackboard;
			return Fail(context, HomeFailureReason.ActorBusy, "ActionMoveToAnchor 无法获取执行宿主。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
		}
		if (!HomeActionGraphTargetResolver.TryResolveLocationById(context, AnchorId, out var location))
		{
			return Fail(context, HomeFailureReason.LostTargetPoint, "ActionMoveToAnchor 无法解析锚点:" + AnchorId + "。", context.Blackboard.SelectedTargetUnitId, context.Blackboard.SelectedTargetPointId);
		}
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		if (state.ActiveRequestId <= 0)
		{
			mCachedWaypoints[0] = location.WorldPosition;
			HomeAsyncRequestStartResult homeAsyncRequestStartResult = host.BeginMove(new HomeActorMoveRequest
			{
				ActorId = context.Blackboard.ActorId,
				ActorType = context.Blackboard.ActorType,
				TargetSpaceId = location.SpaceId,
				TargetUnitId = location.UnitId,
				TargetPointId = location.LocationId,
				Waypoints = mCachedWaypoints,
				RouteMoveSpeed = ((MoveSpeed <= 0f) ? 1f : MoveSpeed),
				StopDistance = StopDistance
			});
			if (!homeAsyncRequestStartResult.IsAccepted)
			{
				return Fail(context, (homeAsyncRequestStartResult.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeAsyncRequestStartResult.FailureReason, "ActionMoveToAnchor 发起局部移动失败。", context.Blackboard.SelectedTargetUnitId, context.Blackboard.SelectedTargetPointId);
			}
			state.ActiveRequestId = homeAsyncRequestStartResult.RequestId;
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		HomeAsyncRequestStatus homeAsyncRequestStatus = host.PollMove(state.ActiveRequestId);
		if (homeAsyncRequestStatus.State == HomeAsyncRequestState.Running)
		{
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		ActionNodeRuntimeUtility.ClearState(context, NodeId);
		if (homeAsyncRequestStatus.State == HomeAsyncRequestState.Success)
		{
			ActionNodeRuntimeUtility.ApplyResolvedLocationSorting(host, location, "ActionMoveToAnchorNode");
			ActionNodeRuntimeUtility.WriteResolvedLocationToBlackboard(context.Blackboard, location);
			return HomeGraphNodeStatus.Success;
		}
		return Fail(context, HomeFailureReason.NavigationAborted, "ActionMoveToAnchor 轮询局部移动失败。", context.Blackboard.SelectedTargetUnitId, context.Blackboard.SelectedTargetPointId);
	}

	public void AbortPendingRequest(HomeGraphExecutionContext context, HomeNodeRuntimeState state)
	{
		if (state.ActiveRequestId > 0 && ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			host.AbortMove(state.ActiveRequestId);
		}
	}

	public ActionMoveToAnchorNode()
	{
	}
}
}
