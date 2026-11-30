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
public static class ActionNodeRuntimeUtility
{
	internal static bool TryGetExecutionHost(HomeGraphExecutionContext context, out IHomeActorExecutionHost host)
	{
		host = null;
		return context.ServiceCenter.ActorHostRegistry.TryGetExecutionHost(context.Blackboard.ActorType, context.Blackboard.ActorId, out host);
	}

	internal static HomeNodeRuntimeState GetState(HomeGraphExecutionContext context, int nodeId)
	{
		return context.RuntimeStateStore.GetOrCreateState(nodeId);
	}

	private static void SaveState(HomeGraphExecutionContext context, int nodeId, HomeNodeRuntimeState state)
	{
		context.RuntimeStateStore.SetState(nodeId, state);
	}

	internal static void MarkRunning(HomeGraphExecutionContext context, int nodeId, ref HomeNodeRuntimeState state)
	{
		state.IsRunning = true;
		if (state.RunningStartTickIndex < 0)
		{
			state.RunningStartTickIndex = context.CurrentTickIndex;
		}
		SaveState(context, nodeId, state);
	}

	internal static void ClearState(HomeGraphExecutionContext context, int nodeId)
	{
		context.RuntimeStateStore.ClearState(nodeId);
	}

	internal static void ApplyResolvedLocationSorting(IHomeActorExecutionHost executionHost, HomeResolvedLocation location, string actionName)
	{
		if (location.Sorting.TryBuildRenderState(out var state) && !executionHost.TryApplyRenderState(state))
		{

			Debug.LogWarning("Official ActionNodeRuntimeUtility.ApplyResolvedLocationSorting");
		}
	}

	internal static HomeGraphNodeStatus ExitForceFinishingSustainWait(HomeGraphExecutionContext context, int nodeId, HomeNodeRuntimeState state)
	{
		if (state.IsRunning)
		{
			ClearState(context, nodeId);
		}
		return HomeGraphNodeStatus.Success;
	}

	internal static void WriteStableSelectionToBlackboard(HomeActorBlackboard blackboard)
	{
		string selectedTargetSpaceId = blackboard.SelectedTargetSpaceId;
		string selectedTargetUnitId = blackboard.SelectedTargetUnitId;
		string selectedTargetPointId = blackboard.SelectedTargetPointId;
		blackboard.SetCurrentStableUnitPoint(selectedTargetSpaceId, selectedTargetUnitId, selectedTargetPointId);
	}

	private static void WriteStableRouteNodeToBlackboard(HomeActorBlackboard blackboard, string spaceId, string routeNodeId)
	{
		blackboard.SetCurrentStableRouteNode(spaceId, routeNodeId);
	}

	public static void WriteResolvedLocationToBlackboard(HomeActorBlackboard blackboard, HomeResolvedLocation location)
	{
		switch (location.Kind)
		{
		case EHomeResolvedLocationKind.RouteNode:
			WriteStableRouteNodeToBlackboard(blackboard, location.SpaceId, location.LocationId);
			break;
		case EHomeResolvedLocationKind.UnitPoint:
			WriteStablePointToBlackboard(blackboard, location.SpaceId, location.UnitId, location.LocationId);
			break;
		case EHomeResolvedLocationKind.ChannelAnchor:
			break;
		}
	}

	internal static void WriteStablePointToBlackboard(HomeActorBlackboard blackboard, string spaceId, string unitId, string pointId)
	{
		blackboard.SetCurrentStableUnitPoint(spaceId, unitId, pointId);
	}

	internal static float ResolveRuntimeTime(HomeGraphExecutionContext context)
	{
		return Math.Max(0f, context.CurrentRuntimeTime);
	}
}
}
