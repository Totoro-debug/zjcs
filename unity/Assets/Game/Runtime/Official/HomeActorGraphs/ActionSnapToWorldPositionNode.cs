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
[CreateNodeMenu("行为节点/瞬移到指定坐标")]
[NodeTint("#2D8F5B")]
[NodeWidth(280)]
public sealed class ActionSnapToWorldPositionNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public Vector3 WorldPosition;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionSnapToWorldPositionNode 无法获取执行宿主。", context?.Blackboard?.SelectedTargetUnitId, context?.Blackboard?.SelectedTargetPointId);
		}
		if (!host.TrySnapToPos(WorldPosition))
		{
			return Fail(context, HomeFailureReason.PlanFailed, $"ActionSnapToWorldPositionNode 执行 SnapToPose 失败，WorldPosition:{WorldPosition}。");
		}
		return HomeGraphNodeStatus.Success;
	}
}
}
