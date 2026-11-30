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
[CreateNodeMenu("行为节点/移动到随机相邻路由边")]
[NodeTint("#2D8F5B")]
[NodeWidth(450)]
public sealed class ActionMoveToRandomConnectedRouteEdgeNode : HomeActionNodeBase, IActionMoveNode
{
	private readonly List<Vector3> mCachedWaypoints = new List<Vector3>(1) { default };

	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[HomeReferenceSelector(HomeReferenceKind.RouteNodeId, true, false)]
	public string OriginRouteNodeId;

	[HomeReferenceSelector(HomeReferenceKind.RouteNodeId, true, false)]
	public List<string> CandidateRouteNodeIds = new List<string>();

	public float TMin;

	public float TMax = 1f;

	public float MoveSpeed = -1f;

	public float StopDistance = -1f;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionMoveToRandomConnectedRouteEdge 无法获取执行宿主。");
		}
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		if (state.ActiveRequestId <= 0)
		{
			if (!TryBuildRandomTemporaryRouteEdgePosition(context, out var temporaryPosition, out var failureDetail))
			{
				return Fail(context, HomeFailureReason.PlanFailed, failureDetail);
			}
			mCachedWaypoints[0] = temporaryPosition.WorldPosition;
			HomeAsyncRequestStartResult homeAsyncRequestStartResult = host.BeginMove(new HomeActorMoveRequest
			{
				ActorId = context.Blackboard.ActorId,
				ActorType = context.Blackboard.ActorType,
				TargetSpaceId = temporaryPosition.SpaceId,
				TargetUnitId = string.Empty,
				TargetPointId = string.Empty,
				Waypoints = mCachedWaypoints,
				RouteMoveSpeed = ((MoveSpeed <= 0f) ? 1f : MoveSpeed),
				StopDistance = StopDistance
			});
			if (!homeAsyncRequestStartResult.IsAccepted)
			{
				return Fail(context, (homeAsyncRequestStartResult.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeAsyncRequestStartResult.FailureReason, "ActionMoveToRandomConnectedRouteEdge 发起局部移动失败。");
			}
			state.ActiveRequestId = homeAsyncRequestStartResult.RequestId;
			state.ActiveTemporaryRouteEdgePosition = temporaryPosition;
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
			HomeTemporaryRouteEdgePosition activeTemporaryRouteEdgePosition = state.ActiveTemporaryRouteEdgePosition;
			context.Blackboard.SetCurrentTemporaryRouteEdgePosition(activeTemporaryRouteEdgePosition.SpaceId, activeTemporaryRouteEdgePosition.EndpointA, activeTemporaryRouteEdgePosition.EndpointB, activeTemporaryRouteEdgePosition.WorldPosition);
			return HomeGraphNodeStatus.Success;
		}
		return Fail(context, (homeAsyncRequestStatus.FailureReason == HomeFailureReason.None) ? HomeFailureReason.NavigationAborted : homeAsyncRequestStatus.FailureReason, "ActionMoveToRandomConnectedRouteEdge 轮询局部移动失败。");
	}

	public void AbortPendingRequest(HomeGraphExecutionContext context, HomeNodeRuntimeState state)
	{
		if (state.ActiveRequestId > 0 && ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			host.AbortMove(state.ActiveRequestId);
		}
	}

	private bool TryBuildRandomTemporaryRouteEdgePosition(HomeGraphExecutionContext context, out HomeTemporaryRouteEdgePosition temporaryPosition, out string failureDetail)
	{
		temporaryPosition = default;
		failureDetail = string.Empty;
		if (!ValidateConfiguration(out failureDetail))
		{
			return false;
		}
		string currentSpaceId = context.Blackboard.CurrentSpaceId;
		HomeRuntimeSpaceNavigationGraph homeRuntimeSpaceNavigationGraph = context.Snapshot.TryGetSpaceNavigationGraph(currentSpaceId);
		if (homeRuntimeSpaceNavigationGraph == null)
		{
			failureDetail = "ActionMoveToRandomConnectedRouteEdge 找不到 Space 导航图：space='" + currentSpaceId + "'。";
			return false;
		}
		if (!homeRuntimeSpaceNavigationGraph.RouteNodeIndexMap.TryGetValue(OriginRouteNodeId, out var value))
		{
			failureDetail = "ActionMoveToRandomConnectedRouteEdge 找不到 Origin RouteNode：space='" + currentSpaceId + "', origin='" + OriginRouteNodeId + "'。";
			return false;
		}
		if (!TrySelectRandomCandidate(homeRuntimeSpaceNavigationGraph, value, out var routeNodeId, out var worldPosition))
		{
			failureDetail = $"ActionMoveToRandomConnectedRouteEdge 没有合法候选边：space='{currentSpaceId}', origin='{OriginRouteNodeId}', candidateCount={CandidateRouteNodeIds.Count}。";
			return false;
		}
		Vector3 worldPosition2 = homeRuntimeSpaceNavigationGraph.Nodes[value].WorldPosition;
		float num = Random.Range(TMin, TMax);
		temporaryPosition = new HomeTemporaryRouteEdgePosition
		{
			SpaceId = currentSpaceId,
			EndpointA = OriginRouteNodeId,
			EndpointB = routeNodeId,
			WorldPosition = Vector3.Lerp(worldPosition2, worldPosition, num)
		};
		return true;
	}

	private bool ValidateConfiguration(out string failureDetail)
	{
		failureDetail = string.Empty;
		if (string.IsNullOrEmpty(OriginRouteNodeId))
		{
			failureDetail = "ActionMoveToRandomConnectedRouteEdge 配置错误：OriginRouteNodeId 为空。";
			return false;
		}
		if (CandidateRouteNodeIds.Count == 0)
		{
			failureDetail = "ActionMoveToRandomConnectedRouteEdge 配置错误：CandidateRouteNodeIds 不能为空, origin='" + OriginRouteNodeId + "'。";
			return false;
		}
		if (TMin < 0f || TMin > 1f || TMax < 0f || TMax > 1f || TMin > TMax)
		{
			failureDetail = $"ActionMoveToRandomConnectedRouteEdge 配置错误：TMin/TMax 必须满足 0 <= TMin <= TMax <= 1，当前 TMin={TMin}, TMax={TMax}。";
			return false;
		}
		return true;
	}

	private bool TrySelectRandomCandidate(HomeRuntimeSpaceNavigationGraph graph, int originGraphNodeIndex, out string routeNodeId, out Vector3 worldPosition)
	{
		routeNodeId = string.Empty;
		worldPosition = default;
		int num = 0;
		for (int i = 0; i < CandidateRouteNodeIds.Count; i++)
		{
			string text = CandidateRouteNodeIds[i];

			bool enabled = false;
			int value;
			if (string.IsNullOrEmpty(text))
			{

				Debug.LogWarning("Official ActionMoveToRandomConnectedRouteEdgeNode.TrySelectRandomCandidate");
			}
			else if (!graph.RouteNodeIndexMap.TryGetValue(text, out value))
			{

				Debug.LogWarning("Official ActionMoveToRandomConnectedRouteEdgeNode.TrySelectRandomCandidate");
			}
			else if (!HasExplicitRouteNodeEdge(graph, originGraphNodeIndex, value))
			{

				Debug.LogWarning("Official ActionMoveToRandomConnectedRouteEdgeNode.TrySelectRandomCandidate");
			}
			else
			{
				num++;
				if (Random.Range(0, num) == 0)
				{
					routeNodeId = text;
					worldPosition = graph.Nodes[value].WorldPosition;
				}
			}
		}
		return num > 0;
	}

	private static bool HasExplicitRouteNodeEdge(HomeRuntimeSpaceNavigationGraph graph, int originGraphNodeIndex, int candidateGraphNodeIndex)
	{
		if (!graph.Adjacency.TryGetValue(originGraphNodeIndex, out var value))
		{
			return false;
		}
		for (int i = 0; i < value.Count; i++)
		{
			int num = value[i];
			if (num >= 0 && num < graph.Edges.Count)
			{
				HomeRuntimeSpaceNavigationEdge homeRuntimeSpaceNavigationEdge = graph.Edges[num];
				if (homeRuntimeSpaceNavigationEdge.SourceDefinitionIndex >= 0 && homeRuntimeSpaceNavigationEdge.ToNodeIndex == candidateGraphNodeIndex)
				{
					return true;
				}
			}
		}
		return false;
	}

	public ActionMoveToRandomConnectedRouteEdgeNode()
	{
	}
}
}
