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
[CreateNodeMenu("装饰节点/随机")]
[NodeTint("#6A5ACD")]
[NodeWidth(300)]
public sealed class ActionRandomNode : HomeActionCompositeNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Multiple, dynamicPortList = true, flowConnectionType = FlowConnectionType.Main)]
	public List<NodePort> Children;

	protected override string ChildrenPortFieldName => "Children";

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeActionNodeBase[] orderedChildren = GetOrderedChildren();
		if (orderedChildren.Length == 0)
		{
			ClearRunningState(context);
			return Fail(context, HomeFailureReason.PlanFailed, "ActionRandomNode 没有可执行子节点。");
		}
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(NodeId);
		int num = ResolveChildIndex(context, orderedChildren, orCreateState);
		switch (context.ExecuteNode(orderedChildren[num]))
		{
		case HomeGraphNodeStatus.Running:
			orCreateState.IsRunning = true;
			orCreateState.ProgressIndex = num;
			orCreateState.RunningStartTickIndex = context.CurrentTickIndex;
			context.RuntimeStateStore.SetState(NodeId, orCreateState);
			return HomeGraphNodeStatus.Running;
		case HomeGraphNodeStatus.Success:
			ClearRunningState(context);
			return HomeGraphNodeStatus.Success;
		case HomeGraphNodeStatus.Failure:
			ClearRunningState(context);
			return HomeGraphNodeStatus.Failure;
		default:
			ClearRunningState(context);
			return HomeGraphNodeStatus.Failure;
		}
	}

	private int ResolveChildIndex(HomeGraphExecutionContext context, HomeActionNodeBase[] childNodes, HomeNodeRuntimeState state)
	{
		if (state.IsRunning && state.ProgressIndex >= 0 && state.ProgressIndex < childNodes.Length)
		{
			return state.ProgressIndex;
		}
		int result = (state.ProgressIndex = HomeScheduleRandom.Range(0, childNodes.Length, context.ServiceCenter.RandomRange));
		context.RuntimeStateStore.SetState(NodeId, state);
		return result;
	}

	private void ClearRunningState(HomeGraphExecutionContext context)
	{
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(NodeId);
		orCreateState.IsRunning = false;
		orCreateState.ProgressIndex = 0;
		orCreateState.RunningStartTickIndex = -1;
		context.RuntimeStateStore.SetState(NodeId, orCreateState);
	}
}
}
