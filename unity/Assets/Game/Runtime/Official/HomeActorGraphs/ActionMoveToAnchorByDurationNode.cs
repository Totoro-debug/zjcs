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
[CreateNodeMenu("行为节点/按时间移动到锚点")]
[NodeTint("#2D8F5B")]
[NodeWidth(290)]
public sealed class ActionMoveToAnchorByDurationNode : HomeActionNodeBase, IActionMoveNode
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[HomeReferenceSelector(HomeReferenceKind.AnchorId, true, false)]
	public string AnchorId;

	public float DurationSeconds = 1f;

	public float StopDistance = -1f;

	private readonly List<Vector3> mCachedWaypoints = new List<Vector3>(1) { default };

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeActorBlackboard blackboard = context.Blackboard;
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionMoveToAnchorByDuration 无法获取执行宿主。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
		}
		if (!HomeActionGraphTargetResolver.TryResolveLocationById(context, AnchorId, out var location))
		{
			return Fail(context, HomeFailureReason.LostTargetPoint, "ActionMoveToAnchorByDuration 无法解析锚点:" + AnchorId + "。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
		}
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		if (state.ActiveRequestId <= 0)
		{
			float durationSeconds = DurationSeconds;
			if (durationSeconds <= 0f)
			{
				return Fail(context, HomeFailureReason.RequestError, $"ActionMoveToAnchorByDuration 时长配置非法，DurationSeconds:{DurationSeconds}。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
			}
			float routeMoveSpeed = ResolveMoveSpeed(host.GameObject.transform.localPosition, location.WorldPosition, durationSeconds);
			mCachedWaypoints[0] = location.WorldPosition;
			HomeAsyncRequestStartResult homeAsyncRequestStartResult = host.BeginMove(new HomeActorMoveRequest
			{
				ActorId = blackboard.ActorId,
				ActorType = blackboard.ActorType,
				TargetSpaceId = location.SpaceId,
				TargetUnitId = location.UnitId,
				TargetPointId = location.LocationId,
				Waypoints = mCachedWaypoints,
				RouteMoveSpeed = routeMoveSpeed,
				StopDistance = StopDistance
			});
			if (!homeAsyncRequestStartResult.IsAccepted)
			{
				return Fail(context, (homeAsyncRequestStartResult.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeAsyncRequestStartResult.FailureReason, "ActionMoveToAnchorByDuration 发起局部移动失败。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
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
			ActionNodeRuntimeUtility.ApplyResolvedLocationSorting(host, location, "ActionMoveToAnchorByDurationNode");
			ActionNodeRuntimeUtility.WriteResolvedLocationToBlackboard(blackboard, location);
			return HomeGraphNodeStatus.Success;
		}
		return Fail(context, HomeFailureReason.NavigationAborted, "ActionMoveToAnchorByDuration 轮询局部移动失败。", blackboard.SelectedTargetUnitId, blackboard.SelectedTargetPointId);
	}

	private static float ResolveMoveSpeed(Vector3 currentPosition, Vector3 targetPosition, float moveDuration)
	{
		Vector2 val = new Vector2(currentPosition.x, currentPosition.y);
		Vector2 val2 = new Vector2(targetPosition.x, targetPosition.y);
		return Vector2.Distance(val, val2) / moveDuration;
	}

	public void AbortPendingRequest(HomeGraphExecutionContext context, HomeNodeRuntimeState state)
	{
		if (state.ActiveRequestId > 0 && ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			host.AbortMove(state.ActiveRequestId);
		}
	}

	public ActionMoveToAnchorByDurationNode()
	{
	}
}
}
