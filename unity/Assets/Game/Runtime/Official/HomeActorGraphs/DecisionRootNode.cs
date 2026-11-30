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
[CreateNodeMenu("")]
[NodeWidth(200)]
public sealed class DecisionRootNode : HomeDecisionNodeBase
{
	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Output;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeDecisionNodeBase firstOutputConnectedNode = GetFirstOutputConnectedNode<HomeDecisionNodeBase>("Output");
		if ((Object)(object)firstOutputConnectedNode == (Object)null)
		{
			return Fail(context, HomeFailureReason.PlanFailed, "DecisionRoot 未连接后继节点。");
		}
		return context.ExecuteNode(firstOutputConnectedNode);
	}
}
}
