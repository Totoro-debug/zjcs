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
[CreateNodeMenu("条件节点/性别")]
[NodeTint("#C98A2E")]
[NodeWidth(260)]
public sealed class ActionSexConditionNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Male;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Female;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		string text = ((context.ServiceCenter.HomeData.PlayerData.Sex == Sex.Male) ? "Male" : "Female");
		HomeActionNodeBase firstOutputConnectedNode = GetFirstOutputConnectedNode<HomeActionNodeBase>(text);
		if ((Object)(object)firstOutputConnectedNode == (Object)null)
		{
			return Fail(context, HomeFailureReason.PlanFailed, "ActionSexConditionNode 分支未连接，Port:" + text + "。");
		}
		return context.ExecuteNode(firstOutputConnectedNode);
	}
}
}
