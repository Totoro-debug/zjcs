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
public sealed class HomeGraphFailureInfo
{
	public HomeGraphType GraphType;

	public HomeFailureReason Reason;

	public int NodeId;

	public string NodeName;

	public string Detail;

	public string FailedUnitId;

	public string FailedPointId;

	public int TickIndex;

	public float RuntimeTime;

	public override string ToString()
	{
		return $"[GraphFailure] GraphType: {GraphType}, Reason: {Reason}, NodeName: {NodeName}, Detail: {Detail}, FailedUnitId: {FailedUnitId}, FailedPointId: {FailedPointId}, RuntimeTime: {RuntimeTime:F2}";
	}
}
}
