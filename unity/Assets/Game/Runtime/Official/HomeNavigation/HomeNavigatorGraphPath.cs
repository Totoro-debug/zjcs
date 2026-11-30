// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public sealed class HomeNavigatorGraphPath
{
	public List<int> NodeIndices = new List<int>();

	public List<Vector3> Waypoints = new List<Vector3>();

	public float TotalCost;
}
}
