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
[CreateNodeMenu("组合节点/选择")]
[NodeTint("#4A78D0")]
[NodeWidth(180)]
public sealed class DecisionSelectorNode : HomeDecisionCompositeNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Input;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Multiple, dynamicPortList = true, flowConnectionType = FlowConnectionType.Branch)]
	public List<NodePort> Children;

	protected override string ChildrenPortFieldName => "Children";

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeDecisionNodeBase[] orderedChildren = GetOrderedChildren();
		if (orderedChildren.Length == 0)
		{
			ClearRunningState(context);
			return Fail(context, HomeFailureReason.PlanFailed, "DecisionSelector 没有可执行子节点。");
		}
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(NodeId);
		for (int i = orCreateState.ProgressIndex; i < orderedChildren.Length; i++)
		{
			switch (context.ExecuteNode(orderedChildren[i]))
			{
			case HomeGraphNodeStatus.Running:
				orCreateState.IsRunning = true;
				orCreateState.ProgressIndex = i;
				orCreateState.RunningStartTickIndex = context.CurrentTickIndex;
				context.RuntimeStateStore.SetState(NodeId, orCreateState);
				return HomeGraphNodeStatus.Running;
			case HomeGraphNodeStatus.Success:
				ClearRunningState(context);
				return HomeGraphNodeStatus.Success;
			}
			orCreateState.ProgressIndex = i + 1;
			context.RuntimeStateStore.SetState(NodeId, orCreateState);
		}
		ClearRunningState(context);
		return HomeGraphNodeStatus.Failure;
	}

	private void ClearRunningState(HomeGraphExecutionContext context)
	{
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(NodeId);
		orCreateState.IsRunning = false;
		orCreateState.ProgressIndex = 0;
		context.RuntimeStateStore.SetState(NodeId, orCreateState);
	}
}
}
