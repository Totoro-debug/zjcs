// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public sealed class HomeNavigatorMoveStep
{
	public string SpaceId;

	public int FromGraphNodeIndex = -1;

	public int ToGraphNodeIndex = -1;

	public List<int> GraphNodePath = new List<int>();

	public List<Vector3> Waypoints = new List<Vector3>();

	public int GraphNodePathWaypointOffset;

	public float TotalCost;

	public string TargetUnitId;

	public string TargetPointId;
}
}
