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
[CreateNodeMenu("条件节点/立即进入判断")]
[NodeTint("#C98A2E")]
[NodeWidth(260)]
public sealed class ActionImmediateEntryConditionNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Immediate;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Normal;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (context.Blackboard == null)
		{
			return Fail(context, HomeFailureReason.RequestError, "ActionImmediateEntryCondition 缺少 Blackboard。");
		}
		string text = (context.Blackboard.IsCurrentActionImmediateEntry ? "Immediate" : "Normal");
		HomeActionNodeBase firstOutputConnectedNode = GetFirstOutputConnectedNode<HomeActionNodeBase>(text);
		if ((Object)(object)firstOutputConnectedNode == (Object)null)
		{
			return Fail(context, HomeFailureReason.PlanFailed, "ActionImmediateEntryCondition 分支未连接，Port:" + text + "。");
		}
		return context.ExecuteNode(firstOutputConnectedNode);
	}
}
}
