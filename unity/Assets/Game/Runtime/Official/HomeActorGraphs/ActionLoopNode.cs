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
[CreateNodeMenu("装饰节点/循环")]
[NodeTint("#6A5ACD")]
[NodeWidth(260)]
public sealed class ActionLoopNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[Output(ShowBackingValue.Never, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Child;

	[Tooltip("循环次数，<= 0 表示无限循环")]
	public int LoopCount = -1;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeActionNodeBase firstOutputConnectedNode = GetFirstOutputConnectedNode<HomeActionNodeBase>("Child");
		if ((Object)(object)firstOutputConnectedNode == (Object)null)
		{
			return Fail(context, HomeFailureReason.PlanFailed, "ActionLoopNode 子节点未连接。");
		}
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(NodeId);
		if (LoopCount > 0 && orCreateState.ProgressIndex >= LoopCount)
		{
			ClearState(context);
			return HomeGraphNodeStatus.Success;
		}
		switch (context.ExecuteNode(firstOutputConnectedNode))
		{
		case HomeGraphNodeStatus.Running:
			orCreateState.IsRunning = true;
			orCreateState.RunningStartTickIndex = context.CurrentTickIndex;
			context.RuntimeStateStore.SetState(NodeId, orCreateState);
			return HomeGraphNodeStatus.Running;
		case HomeGraphNodeStatus.Failure:
			ClearState(context);
			return HomeGraphNodeStatus.Failure;
		case HomeGraphNodeStatus.Success:
			orCreateState.ProgressIndex++;
			if (LoopCount > 0 && orCreateState.ProgressIndex >= LoopCount)
			{
				ClearState(context);
				return HomeGraphNodeStatus.Success;
			}
			orCreateState.IsRunning = true;
			orCreateState.RunningStartTickIndex = context.CurrentTickIndex;
			context.RuntimeStateStore.SetState(NodeId, orCreateState);
			return HomeGraphNodeStatus.Running;
		default:
			return HomeGraphNodeStatus.Failure;
		}
	}

	private void ClearState(HomeGraphExecutionContext context)
	{
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(NodeId);
		orCreateState.IsRunning = false;
		orCreateState.ProgressIndex = 0;
		orCreateState.RunningStartTickIndex = -1;
		context.RuntimeStateStore.SetState(NodeId, orCreateState);
	}
}
}
