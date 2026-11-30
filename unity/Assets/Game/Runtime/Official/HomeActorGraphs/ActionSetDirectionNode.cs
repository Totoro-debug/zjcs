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
[CreateNodeMenu("行为节点/设置方向")]
[NodeTint("#2D8F5B")]
[NodeWidth(260)]
public sealed class ActionSetDirectionNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public HorizontalDir Direction;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionFade 无法获取执行宿主。");
		}
		host.SetDirection(Direction);
		ActionNodeRuntimeUtility.ClearState(context, NodeId);
		return HomeGraphNodeStatus.Success;
	}
}
}
