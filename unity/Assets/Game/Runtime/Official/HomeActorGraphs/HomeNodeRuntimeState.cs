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
public struct HomeNodeRuntimeState
{
	public bool IsRunning;

	public int RunningStartTickIndex;

	public int ProgressIndex;

	public int ActiveRequestId;

	public HomeTemporaryRouteEdgePosition ActiveTemporaryRouteEdgePosition;

	public bool IsNavigatorStarted;

	public float RuntimeStartSeconds;

	public static HomeNodeRuntimeState Default => new HomeNodeRuntimeState
	{
		IsRunning = false,
		RunningStartTickIndex = -1,
		ProgressIndex = 0,
		ActiveRequestId = 0,
		ActiveTemporaryRouteEdgePosition = default,
		IsNavigatorStarted = false,
		RuntimeStartSeconds = 0f
	};

	public int GetRunningDuration(int currentTickIndex)
	{
		return currentTickIndex - RunningStartTickIndex;
	}
}
}
