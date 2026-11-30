// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public static class HomeNavigatorPlanner
{
	private static readonly List<HomeRuntimeChannelLink> sChannelChain = new List<HomeRuntimeChannelLink>();

	private static readonly Queue<string> sBfsQueue = new Queue<string>();

	private static readonly HashSet<string> sBfsVisited = new HashSet<string>();

	private static readonly Dictionary<string, HomeRuntimeChannelLink> sBfsParent = new Dictionary<string, HomeRuntimeChannelLink>();

	private static readonly List<HomeRuntimeChannelLink> sBfsChain = new List<HomeRuntimeChannelLink>();

	private static readonly List<float> sDijkstraDistances = new List<float>();

	private static readonly List<int> sDijkstraPrevious = new List<int>();

	private static readonly List<bool> sDijkstraVisited = new List<bool>();

	private static readonly List<int> sDijkstraReversedPath = new List<int>();

	public static bool TryBuildUnitPointPlan(HomeRuntimeBindingSnapshot snapshot, HomeNavigatorStartArgs args, out HomeNavigatorPlan plan, out HomeFailureReason failureReason)
	{
		plan = null;
		failureReason = HomeFailureReason.None;
		int num = snapshot.TryFindUnitPointNavigationNodeIndex(args.TargetSpaceId, args.TargetUnitId, args.TargetPointId);
		if (num < 0)
		{
			failureReason = HomeFailureReason.TargetInvalid;
			return false;
		}
		if (TryBuildTemporaryRouteEdgeStartPlan(snapshot, args, num, out plan))
		{
			return true;
		}
		int num2 = ResolveCurrentStartGraphNodeIndex(snapshot, args);
		if (num2 < 0)
		{
			failureReason = HomeFailureReason.RequestError;
			return false;
		}
		if (string.Equals(args.CurrentSpaceId, args.TargetSpaceId, StringComparison.Ordinal))
		{
			HomeRuntimeSpaceNavigationGraph graph = snapshot.TryGetSpaceNavigationGraph(args.CurrentSpaceId);
			plan = BuildSameSpaceGraphPlan(graph, args.CurrentSpaceId, num2, num, args.TargetUnitId, args.TargetPointId);
		}
		else
		{
			plan = BuildCrossSpaceGraphPlan(snapshot, args.CurrentSpaceId, num2, args.TargetSpaceId, num, args.TargetUnitId, args.TargetPointId);
		}
		if (plan == null)
		{
			failureReason = HomeFailureReason.PlanFailed;
			return false;
		}
		return true;
	}

	public static HomeNavigatorPlan BuildSameSpaceGraphPlan(HomeRuntimeSpaceNavigationGraph graph, string spaceId, int fromGraphNodeIndex, int toGraphNodeIndex, string targetUnitId, string targetPointId)
	{
		HomeNavigatorPlan homeNavigatorPlan = new HomeNavigatorPlan();
		if (fromGraphNodeIndex == toGraphNodeIndex)
		{
			return homeNavigatorPlan;
		}
		if (!TryBuildGraphNodePath(graph, fromGraphNodeIndex, toGraphNodeIndex, out var path, out var _))
		{
			return null;
		}
		homeNavigatorPlan.Steps.Add(new HomeNavigatorPlanStep
		{
			StepKind = EHomeNavigatorStepKind.MoveOnRoute,
			Move = new HomeNavigatorMoveStep
			{
				SpaceId = spaceId,
				FromGraphNodeIndex = fromGraphNodeIndex,
				ToGraphNodeIndex = toGraphNodeIndex,
				GraphNodePath = path.NodeIndices,
				Waypoints = path.Waypoints,
				TotalCost = path.TotalCost,
				TargetUnitId = targetUnitId,
				TargetPointId = targetPointId
			}
		});
		return homeNavigatorPlan;
	}

	public static HomeNavigatorPlan BuildCrossSpaceGraphPlan(HomeRuntimeBindingSnapshot snapshot, string fromSpaceId, int fromGraphNodeIndex, string toSpaceId, int toGraphNodeIndex, string targetUnitId, string targetPointId)
	{
		sChannelChain.Clear();
		if (!TryBuildChannelChain(snapshot, fromSpaceId, toSpaceId, sChannelChain) || sChannelChain.Count == 0)
		{
			return null;
		}
		HomeNavigatorPlan homeNavigatorPlan = new HomeNavigatorPlan();
		int count = sChannelChain.Count;
		HomeRuntimeChannelLink homeRuntimeChannelLink = sChannelChain[0];
		if (fromGraphNodeIndex != homeRuntimeChannelLink.FromGraphNodeIndex)
		{
			if (!TryBuildGraphMoveStep(snapshot, fromSpaceId, fromGraphNodeIndex, homeRuntimeChannelLink.FromGraphNodeIndex, string.Empty, string.Empty, out var moveStep))
			{
				return null;
			}
			homeNavigatorPlan.Steps.Add(new HomeNavigatorPlanStep
			{
				StepKind = EHomeNavigatorStepKind.MoveOnRoute,
				Move = moveStep
			});
		}
		for (int i = 0; i < count; i++)
		{
			HomeRuntimeChannelLink homeRuntimeChannelLink2 = sChannelChain[i];
			homeNavigatorPlan.Steps.Add(new HomeNavigatorPlanStep
			{
				StepKind = EHomeNavigatorStepKind.TraverseChannel,
				Traverse = new HomeNavigatorTraverseStep
				{
					ChannelLink = homeRuntimeChannelLink2
				}
			});
			if (i >= count - 1)
			{
				continue;
			}
			HomeRuntimeChannelLink homeRuntimeChannelLink3 = sChannelChain[i + 1];
			if (homeRuntimeChannelLink2.ToGraphNodeIndex != homeRuntimeChannelLink3.FromGraphNodeIndex)
			{
				if (!TryBuildGraphMoveStep(snapshot, homeRuntimeChannelLink2.ToSpaceId, homeRuntimeChannelLink2.ToGraphNodeIndex, homeRuntimeChannelLink3.FromGraphNodeIndex, string.Empty, string.Empty, out var moveStep2))
				{
					return null;
				}
				homeNavigatorPlan.Steps.Add(new HomeNavigatorPlanStep
				{
					StepKind = EHomeNavigatorStepKind.MoveOnRoute,
					Move = moveStep2
				});
			}
		}
		HomeRuntimeChannelLink homeRuntimeChannelLink4 = sChannelChain[count - 1];
		if (homeRuntimeChannelLink4.ToGraphNodeIndex != toGraphNodeIndex)
		{
			if (!TryBuildGraphMoveStep(snapshot, toSpaceId, homeRuntimeChannelLink4.ToGraphNodeIndex, toGraphNodeIndex, targetUnitId, targetPointId, out var moveStep3))
			{
				return null;
			}
			homeNavigatorPlan.Steps.Add(new HomeNavigatorPlanStep
			{
				StepKind = EHomeNavigatorStepKind.MoveOnRoute,
				Move = moveStep3
			});
		}
		return homeNavigatorPlan;
	}

	public static HomeNavigatorPlan BuildSameSpaceTemporaryRouteEdgeStartPlan(HomeRuntimeSpaceNavigationGraph graph, HomeTemporaryRouteEdgePosition temporaryStart, int endpointAGraphNodeIndex, int endpointBGraphNodeIndex, int toGraphNodeIndex, string targetUnitId, string targetPointId)
	{
		float totalCost;
		float totalCost2;
		return ChooseLowerCostPlan(BuildTemporarySameSpaceCandidatePlan(graph, temporaryStart.SpaceId, temporaryStart.WorldPosition, endpointAGraphNodeIndex, toGraphNodeIndex, targetUnitId, targetPointId, out totalCost), planB: BuildTemporarySameSpaceCandidatePlan(graph, temporaryStart.SpaceId, temporaryStart.WorldPosition, endpointBGraphNodeIndex, toGraphNodeIndex, targetUnitId, targetPointId, out totalCost2), costA: totalCost, costB: totalCost2);
	}

	public static HomeNavigatorPlan BuildCrossSpaceTemporaryRouteEdgeStartPlan(HomeRuntimeBindingSnapshot snapshot, HomeTemporaryRouteEdgePosition temporaryStart, int endpointAGraphNodeIndex, int endpointBGraphNodeIndex, string toSpaceId, int toGraphNodeIndex, string targetUnitId, string targetPointId)
	{
		float totalCost;
		float totalCost2;
		return ChooseLowerCostPlan(BuildTemporaryCrossSpaceCandidatePlan(snapshot, temporaryStart, endpointAGraphNodeIndex, toSpaceId, toGraphNodeIndex, targetUnitId, targetPointId, out totalCost), planB: BuildTemporaryCrossSpaceCandidatePlan(snapshot, temporaryStart, endpointBGraphNodeIndex, toSpaceId, toGraphNodeIndex, targetUnitId, targetPointId, out totalCost2), costA: totalCost, costB: totalCost2);
	}

	public static bool TryBuildGraphNodePath(HomeRuntimeSpaceNavigationGraph graph, int fromGraphNodeIndex, int toGraphNodeIndex, out HomeNavigatorGraphPath path, out HomeFailureReason failureReason)
	{
		path = null;
		failureReason = HomeFailureReason.None;
		if (!IsValidGraphNodeIndex(graph, fromGraphNodeIndex) || !IsValidGraphNodeIndex(graph, toGraphNodeIndex))
		{
			failureReason = HomeFailureReason.RequestError;
			return false;
		}
		PrepareDijkstraContainers(graph.Nodes.Count);
		sDijkstraDistances[fromGraphNodeIndex] = 0f;
		while (true)
		{
			int num = FindNextDijkstraNode();
			if (num < 0 || num == toGraphNodeIndex)
			{
				break;
			}
			sDijkstraVisited[num] = true;
			if (!graph.Adjacency.TryGetValue(num, out var value))
			{
				continue;
			}
			for (int i = 0; i < value.Count; i++)
			{
				int num2 = value[i];
				if (num2 < 0 || num2 >= graph.Edges.Count)
				{
					failureReason = HomeFailureReason.PlanFailed;
					return false;
				}
				HomeRuntimeSpaceNavigationEdge homeRuntimeSpaceNavigationEdge = graph.Edges[num2];
				if (!IsValidCost(homeRuntimeSpaceNavigationEdge.Cost) || homeRuntimeSpaceNavigationEdge.FromNodeIndex != num || !IsValidGraphNodeIndex(graph, homeRuntimeSpaceNavigationEdge.ToNodeIndex))
				{
					failureReason = HomeFailureReason.PlanFailed;
					return false;
				}
				if (!sDijkstraVisited[homeRuntimeSpaceNavigationEdge.ToNodeIndex])
				{
					float num3 = sDijkstraDistances[num] + homeRuntimeSpaceNavigationEdge.Cost;
					if (num3 < sDijkstraDistances[homeRuntimeSpaceNavigationEdge.ToNodeIndex])
					{
						sDijkstraDistances[homeRuntimeSpaceNavigationEdge.ToNodeIndex] = num3;
						sDijkstraPrevious[homeRuntimeSpaceNavigationEdge.ToNodeIndex] = num;
					}
				}
			}
		}
		if (float.IsPositiveInfinity(sDijkstraDistances[toGraphNodeIndex]))
		{
			failureReason = HomeFailureReason.PlanFailed;
			return false;
		}
		path = BuildGraphPathResult(graph, fromGraphNodeIndex, toGraphNodeIndex, sDijkstraDistances[toGraphNodeIndex]);
		return true;
	}

	private static bool TryBuildChannelChain(HomeRuntimeBindingSnapshot snapshot, string fromSpaceId, string toSpaceId, List<HomeRuntimeChannelLink> result)
	{
		sBfsQueue.Clear();
		sBfsVisited.Clear();
		sBfsParent.Clear();
		sBfsChain.Clear();
		sBfsQueue.Enqueue(fromSpaceId);
		sBfsVisited.Add(fromSpaceId);
		while (sBfsQueue.Count > 0)
		{
			string text = sBfsQueue.Dequeue();
			if (string.Equals(text, toSpaceId, StringComparison.Ordinal))
			{
				string key = toSpaceId;
				HomeRuntimeChannelLink value;
				while (sBfsParent.TryGetValue(key, out value))
				{
					sBfsChain.Add(value);
					key = value.FromSpaceId;
				}
				for (int num = sBfsChain.Count - 1; num >= 0; num--)
				{
					result.Add(sBfsChain[num]);
				}
				return true;
			}
			foreach (HomeChannelBindingData channel in snapshot.Channels)
			{
				if (IsValidChannelLinkForPlanning(channel.RuntimeAToB) && string.Equals(channel.RuntimeAToB.FromSpaceId, text, StringComparison.Ordinal) && sBfsVisited.Add(channel.RuntimeAToB.ToSpaceId))
				{
					sBfsParent[channel.RuntimeAToB.ToSpaceId] = channel.RuntimeAToB;
					sBfsQueue.Enqueue(channel.RuntimeAToB.ToSpaceId);
				}
				if (IsValidChannelLinkForPlanning(channel.RuntimeBToA) && string.Equals(channel.RuntimeBToA.FromSpaceId, text, StringComparison.Ordinal) && sBfsVisited.Add(channel.RuntimeBToA.ToSpaceId))
				{
					sBfsParent[channel.RuntimeBToA.ToSpaceId] = channel.RuntimeBToA;
					sBfsQueue.Enqueue(channel.RuntimeBToA.ToSpaceId);
				}
			}
		}
		return false;
	}

	private static bool TryBuildGraphMoveStep(HomeRuntimeBindingSnapshot snapshot, string spaceId, int fromGraphNodeIndex, int toGraphNodeIndex, string targetUnitId, string targetPointId, out HomeNavigatorMoveStep moveStep)
	{
		moveStep = null;
		if (!TryBuildGraphNodePath(snapshot.TryGetSpaceNavigationGraph(spaceId), fromGraphNodeIndex, toGraphNodeIndex, out var path, out var _))
		{
			return false;
		}
		moveStep = new HomeNavigatorMoveStep
		{
			SpaceId = spaceId,
			FromGraphNodeIndex = fromGraphNodeIndex,
			ToGraphNodeIndex = toGraphNodeIndex,
			GraphNodePath = path.NodeIndices,
			Waypoints = path.Waypoints,
			GraphNodePathWaypointOffset = 0,
			TotalCost = path.TotalCost,
			TargetUnitId = targetUnitId,
			TargetPointId = targetPointId
		};
		return true;
	}

	private static bool TryBuildTemporaryRouteEdgeStartPlan(HomeRuntimeBindingSnapshot snapshot, HomeNavigatorStartArgs args, int toGraphNodeIndex, out HomeNavigatorPlan plan)
	{
		plan = null;
		if (!args.HasTemporaryRouteEdgeStart || !args.TemporaryRouteEdgeStart.IsValid())
		{
			return false;
		}
		HomeTemporaryRouteEdgePosition temporaryRouteEdgeStart = args.TemporaryRouteEdgeStart;
		HomeRuntimeSpaceNavigationGraph homeRuntimeSpaceNavigationGraph = snapshot.TryGetSpaceNavigationGraph(temporaryRouteEdgeStart.SpaceId);
		if (homeRuntimeSpaceNavigationGraph == null)
		{
			return false;
		}
		if (!TryResolveLegalTemporaryRouteEdgeEndpoints(homeRuntimeSpaceNavigationGraph, temporaryRouteEdgeStart, out var endpointAGraphNodeIndex, out var endpointBGraphNodeIndex))
		{
			return false;
		}
		if (string.Equals(temporaryRouteEdgeStart.SpaceId, args.TargetSpaceId, StringComparison.Ordinal))
		{
			plan = BuildSameSpaceTemporaryRouteEdgeStartPlan(homeRuntimeSpaceNavigationGraph, temporaryRouteEdgeStart, endpointAGraphNodeIndex, endpointBGraphNodeIndex, toGraphNodeIndex, args.TargetUnitId, args.TargetPointId);
		}
		else
		{
			plan = BuildCrossSpaceTemporaryRouteEdgeStartPlan(snapshot, temporaryRouteEdgeStart, endpointAGraphNodeIndex, endpointBGraphNodeIndex, args.TargetSpaceId, toGraphNodeIndex, args.TargetUnitId, args.TargetPointId);
		}
		return plan != null;
	}

	private static bool TryResolveLegalTemporaryRouteEdgeEndpoints(HomeRuntimeSpaceNavigationGraph graph, HomeTemporaryRouteEdgePosition temporaryStart, out int endpointAGraphNodeIndex, out int endpointBGraphNodeIndex)
	{
		endpointAGraphNodeIndex = -1;
		endpointBGraphNodeIndex = -1;
		if (!graph.RouteNodeIndexMap.TryGetValue(temporaryStart.EndpointA, out endpointAGraphNodeIndex) || !graph.RouteNodeIndexMap.TryGetValue(temporaryStart.EndpointB, out endpointBGraphNodeIndex))
		{
			return false;
		}
		if (!graph.IsRouteNode(endpointAGraphNodeIndex) || !graph.IsRouteNode(endpointBGraphNodeIndex))
		{
			return false;
		}
		return HasExplicitRouteNodeEdge(graph, endpointAGraphNodeIndex, endpointBGraphNodeIndex);
	}

	private static bool HasExplicitRouteNodeEdge(HomeRuntimeSpaceNavigationGraph graph, int fromGraphNodeIndex, int toGraphNodeIndex)
	{
		if (!graph.Adjacency.TryGetValue(fromGraphNodeIndex, out var value))
		{
			return false;
		}
		for (int i = 0; i < value.Count; i++)
		{
			int num = value[i];
			if (num >= 0 && num < graph.Edges.Count)
			{
				HomeRuntimeSpaceNavigationEdge homeRuntimeSpaceNavigationEdge = graph.Edges[num];
				if (homeRuntimeSpaceNavigationEdge.SourceDefinitionIndex >= 0 && homeRuntimeSpaceNavigationEdge.ToNodeIndex == toGraphNodeIndex)
				{
					return true;
				}
			}
		}
		return false;
	}

	private static int ResolveCurrentStartGraphNodeIndex(HomeRuntimeBindingSnapshot snapshot, HomeNavigatorStartArgs args)
	{
		int num = snapshot.TryFindUnitPointNavigationNodeIndex(args.CurrentSpaceId, args.CurrentUnitId, args.CurrentPointId);
		if (num >= 0)
		{
			return num;
		}
		if (!string.IsNullOrEmpty(args.CurrentRouteNodeId))
		{
			return snapshot.TryFindRouteNavigationNodeIndex(args.CurrentSpaceId, args.CurrentRouteNodeId);
		}
		return -1;
	}

	private static HomeNavigatorPlan BuildTemporarySameSpaceCandidatePlan(HomeRuntimeSpaceNavigationGraph graph, string spaceId, Vector3 temporaryWorldPosition, int endpointGraphNodeIndex, int toGraphNodeIndex, string targetUnitId, string targetPointId, out float totalCost)
	{
		totalCost = float.PositiveInfinity;
		if (!TryBuildGraphNodePath(graph, endpointGraphNodeIndex, toGraphNodeIndex, out var path, out var _))
		{
			return null;
		}
		float num = Vector3.Distance(temporaryWorldPosition, graph.Nodes[endpointGraphNodeIndex].WorldPosition);
		totalCost = num + path.TotalCost;
		return new HomeNavigatorPlan
		{
			Steps =
			{
				new HomeNavigatorPlanStep
				{
					StepKind = EHomeNavigatorStepKind.MoveOnRoute,
					Move = BuildTemporaryPrefixedMoveStep(spaceId, temporaryWorldPosition, endpointGraphNodeIndex, toGraphNodeIndex, path, num, targetUnitId, targetPointId)
				}
			}
		};
	}

	private static HomeNavigatorPlan BuildTemporaryCrossSpaceCandidatePlan(HomeRuntimeBindingSnapshot snapshot, HomeTemporaryRouteEdgePosition temporaryStart, int endpointGraphNodeIndex, string toSpaceId, int toGraphNodeIndex, string targetUnitId, string targetPointId, out float totalCost)
	{
		totalCost = float.PositiveInfinity;
		HomeRuntimeSpaceNavigationGraph homeRuntimeSpaceNavigationGraph = snapshot.TryGetSpaceNavigationGraph(temporaryStart.SpaceId);
		HomeNavigatorPlan homeNavigatorPlan = BuildCrossSpaceGraphPlan(snapshot, temporaryStart.SpaceId, endpointGraphNodeIndex, toSpaceId, toGraphNodeIndex, targetUnitId, targetPointId);
		if (homeNavigatorPlan == null)
		{
			return null;
		}
		float num = Vector3.Distance(temporaryStart.WorldPosition, homeRuntimeSpaceNavigationGraph.Nodes[endpointGraphNodeIndex].WorldPosition);
		totalCost = num + SumPlanCost(homeNavigatorPlan);
		PrependTemporaryStartToPlan(homeNavigatorPlan, temporaryStart.SpaceId, temporaryStart.WorldPosition, homeRuntimeSpaceNavigationGraph.Nodes[endpointGraphNodeIndex].WorldPosition, endpointGraphNodeIndex, num);
		return homeNavigatorPlan;
	}

	private static HomeNavigatorMoveStep BuildTemporaryPrefixedMoveStep(string spaceId, Vector3 temporaryWorldPosition, int endpointGraphNodeIndex, int toGraphNodeIndex, HomeNavigatorGraphPath graphPath, float temporaryCost, string targetUnitId, string targetPointId)
	{
		List<Vector3> list = new List<Vector3> { temporaryWorldPosition };
		list.AddRange(graphPath.Waypoints);
		return new HomeNavigatorMoveStep
		{
			SpaceId = spaceId,
			FromGraphNodeIndex = endpointGraphNodeIndex,
			ToGraphNodeIndex = toGraphNodeIndex,
			GraphNodePath = graphPath.NodeIndices,
			Waypoints = list,
			GraphNodePathWaypointOffset = 1,
			TotalCost = temporaryCost + graphPath.TotalCost,
			TargetUnitId = targetUnitId,
			TargetPointId = targetPointId
		};
	}

	private static void PrependTemporaryStartToPlan(HomeNavigatorPlan plan, string spaceId, Vector3 temporaryWorldPosition, Vector3 endpointWorldPosition, int endpointGraphNodeIndex, float temporaryCost)
	{
		if (plan.Steps.Count > 0 && plan.Steps[0].StepKind == EHomeNavigatorStepKind.MoveOnRoute)
		{
			HomeNavigatorMoveStep move = plan.Steps[0].Move;
			if (move.SpaceId == spaceId && move.GraphNodePath.Count > 0 && move.GraphNodePath[0] == endpointGraphNodeIndex)
			{
				move.Waypoints.Insert(0, temporaryWorldPosition);
				move.GraphNodePathWaypointOffset = 1;
				move.TotalCost += temporaryCost;
				return;
			}
		}
		HomeNavigatorPlanStep item = new HomeNavigatorPlanStep
		{
			StepKind = EHomeNavigatorStepKind.MoveOnRoute,
			Move = new HomeNavigatorMoveStep
			{
				SpaceId = spaceId,
				FromGraphNodeIndex = endpointGraphNodeIndex,
				ToGraphNodeIndex = endpointGraphNodeIndex,
				GraphNodePath = new List<int> { endpointGraphNodeIndex },
				Waypoints = new List<Vector3> { temporaryWorldPosition, endpointWorldPosition },
				GraphNodePathWaypointOffset = 1,
				TotalCost = temporaryCost,
				TargetUnitId = string.Empty,
				TargetPointId = string.Empty
			}
		};
		plan.Steps.Insert(0, item);
	}

	private static HomeNavigatorPlan ChooseLowerCostPlan(HomeNavigatorPlan planA, float costA, HomeNavigatorPlan planB, float costB)
	{
		if (planA == null)
		{
			return planB;
		}
		if (planB == null)
		{
			return planA;
		}
		if (!(costA <= costB))
		{
			return planB;
		}
		return planA;
	}

	private static float SumPlanCost(HomeNavigatorPlan plan)
	{
		float num = 0f;
		foreach (HomeNavigatorPlanStep step in plan.Steps)
		{
			if (step.StepKind == EHomeNavigatorStepKind.MoveOnRoute && step.Move != null)
			{
				num += step.Move.TotalCost;
			}
		}
		return num;
	}

	private static bool IsValidChannelLinkForPlanning(HomeRuntimeChannelLink link)
	{
		if (link != null && link.FromGraphNodeIndex >= 0)
		{
			return link.ToGraphNodeIndex >= 0;
		}
		return false;
	}

	private static void PrepareDijkstraContainers(int nodeCount)
	{
		sDijkstraDistances.Clear();
		sDijkstraPrevious.Clear();
		sDijkstraVisited.Clear();
		sDijkstraReversedPath.Clear();
		for (int i = 0; i < nodeCount; i++)
		{
			sDijkstraDistances.Add(float.PositiveInfinity);
			sDijkstraPrevious.Add(-1);
			sDijkstraVisited.Add(item: false);
		}
	}

	private static int FindNextDijkstraNode()
	{
		int result = -1;
		float num = float.PositiveInfinity;
		for (int i = 0; i < sDijkstraDistances.Count; i++)
		{
			if (!sDijkstraVisited[i] && sDijkstraDistances[i] < num)
			{
				num = sDijkstraDistances[i];
				result = i;
			}
		}
		return result;
	}

	private static HomeNavigatorGraphPath BuildGraphPathResult(HomeRuntimeSpaceNavigationGraph graph, int fromGraphNodeIndex, int toGraphNodeIndex, float totalCost)
	{
		sDijkstraReversedPath.Clear();
		for (int num = toGraphNodeIndex; num >= 0; num = sDijkstraPrevious[num])
		{
			sDijkstraReversedPath.Add(num);
			if (num == fromGraphNodeIndex)
			{
				break;
			}
		}
		HomeNavigatorGraphPath homeNavigatorGraphPath = new HomeNavigatorGraphPath
		{
			TotalCost = totalCost
		};
		for (int num2 = sDijkstraReversedPath.Count - 1; num2 >= 0; num2--)
		{
			int num3 = sDijkstraReversedPath[num2];
			homeNavigatorGraphPath.NodeIndices.Add(num3);
			homeNavigatorGraphPath.Waypoints.Add(graph.Nodes[num3].WorldPosition);
		}
		return homeNavigatorGraphPath;
	}

	private static bool IsValidGraphNodeIndex(HomeRuntimeSpaceNavigationGraph graph, int nodeIndex)
	{
		if (nodeIndex >= 0)
		{
			return nodeIndex < graph.Nodes.Count;
		}
		return false;
	}

	private static bool IsValidCost(float cost)
	{
		return cost > 0f;
	}
}
}
