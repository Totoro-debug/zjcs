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
[Serializable]
public abstract class HomeGraphNodeBase : Node
{
	public abstract HomeGraphNodeStatus Tick(HomeGraphExecutionContext context);

	public virtual void OnAddedToGraph(NodeGraph graph)
	{
	}

	public virtual void OnRemovedFromGraph(NodeGraph graph)
	{
	}

	protected Node GetFirstOutputConnectedNode(string portName)
	{
		NodePort outputPort = GetOutputPort(portName);
		if (outputPort == null || !outputPort.IsConnected)
		{
			return null;
		}
		return outputPort.Connection?.node;
	}

	public T GetFirstOutputConnectedNode<T>(string portName) where T : Node
	{
		return GetFirstOutputConnectedNode(portName) as T;
	}

	protected HomeGraphNodeStatus Fail(HomeGraphExecutionContext context, HomeFailureReason reason, string detail, string failedUnitId = "", string failedPointId = "")
	{
		if (context == null)
		{
			return HomeGraphNodeStatus.Failure;
		}
		string name = ((object)this).GetType().Name;
		HomeGraphFailureInfo homeGraphFailureInfo = new HomeGraphFailureInfo
		{
			GraphType = context.GraphType,
			Reason = reason,
			NodeId = NodeId,
			NodeName = name,
			Detail = detail,
			FailedUnitId = failedUnitId,
			FailedPointId = failedPointId,
			TickIndex = context.CurrentTickIndex,
			RuntimeTime = context.CurrentRuntimeTime
		};

		Debug.LogError("Official HomeGraphNodeBase.Fail");
		context.CurrentTickFailureInfo = homeGraphFailureInfo;
		return HomeGraphNodeStatus.Failure;
	}
}
}
