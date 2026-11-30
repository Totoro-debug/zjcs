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
public sealed class HomeGraphDebugRuntimeSnapshot
{
	public long ActorId;

	public HomeCharacterType ActorType;

	public HomeGraphType GraphType;

	public string GraphName;

	public int GraphInstanceId;

	public bool IsRunning;

	public int CurrentExecutingNodeId = -1;

	public int LastFailureNodeId = -1;

	public HomeGraphNodeStatus LastTickResult;

	public int CurrentTickIndex;

	public float CurrentTickElapsedTime;

	public HomeDayTime CurrentTime;

	public float CurrentRuntimeTime;

	public List<int> RunningNodeIds = new List<int>();

	public Dictionary<int, HomeNodeRuntimeState> NodeStates = new Dictionary<int, HomeNodeRuntimeState>();

	public HomeActorBlackboard Blackboard;
}
}
