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
[CreateNodeMenu("行为节点/等待")]
[NodeTint("#2D8F5B")]
[NodeWidth(250)]
public sealed class ActionWaitNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public float DurationSeconds = 1f;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		if (!state.IsRunning)
		{
			state.RuntimeStartSeconds = ActionNodeRuntimeUtility.ResolveRuntimeTime(context);
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		float num = ((DurationSeconds < 0f) ? 0f : (DurationSeconds * context.ServiceCenter.HomeEnvironmentManager.HomeTimeScaleRuntime));
		if (ActionNodeRuntimeUtility.ResolveRuntimeTime(context) - state.RuntimeStartSeconds < num)
		{
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		ActionNodeRuntimeUtility.ClearState(context, NodeId);
		return HomeGraphNodeStatus.Success;
	}
}
}
