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
public static class HomeActionGraphTargetResolver
{
	public static bool TryResolveLocationById(HomeGraphExecutionContext context, string locationId, out HomeResolvedLocation location)
	{
		if (string.IsNullOrEmpty(locationId))
		{
			location = default;
			return false;
		}
		HomeRuntimeBindingSnapshot snapshot = context.Snapshot;
		if (snapshot.AnchorToRouteNodeIndex.TryGetValue(locationId, out location))
		{
			return true;
		}
		if (snapshot.AnchorToUnitPointIndex.TryGetValue(locationId, out location))
		{
			return true;
		}
		if (snapshot.AnchorToChannelAnchorIndex.TryGetValue(locationId, out location))
		{
			return true;
		}
		location = default;
		return false;
	}

	public static bool TryResolveSelectedSemanticLocation(HomeGraphExecutionContext context, out Vector3 worldPosition)
	{
		worldPosition = default;
		HomeActorBlackboard blackboard = context.Blackboard;
		if (string.IsNullOrEmpty(blackboard.SelectedTargetSpaceId) || string.IsNullOrEmpty(blackboard.SelectedTargetPointId))
		{
			return false;
		}
		HomeRuntimeBindingSnapshot snapshot = context.Snapshot;
		if (!string.IsNullOrEmpty(blackboard.SelectedTargetUnitId))
		{
			return snapshot.TryResolvePointWorldPosition(blackboard.SelectedTargetSpaceId, blackboard.SelectedTargetPointId, blackboard.SelectedTargetUnitId, out worldPosition);
		}
		return snapshot.TryResolveChannelAnchorWorldPosition(blackboard.SelectedTargetPointId, out worldPosition);
	}
}
}
