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
[CreateNodeMenu("行为节点/瞬移到锚点")]
[NodeTint("#2D8F5B")]
[NodeWidth(280)]
public sealed class ActionSnapToAnchorNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[HomeReferenceSelector(HomeReferenceKind.AnchorId, true, false)]
	public string AnchorId;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionSnapToAnchor 无法获取执行宿主。", context?.Blackboard?.SelectedTargetUnitId, context?.Blackboard?.SelectedTargetPointId);
		}
		if (!HomeActionGraphTargetResolver.TryResolveLocationById(context, AnchorId, out var location))
		{
			return Fail(context, HomeFailureReason.LostTargetPoint, "ActionSnapToAnchor 无法解析锚点:" + AnchorId + "。", context.Blackboard.SelectedTargetUnitId, context.Blackboard.SelectedTargetPointId);
		}
		if (!host.TrySnapToPos(location.WorldPosition))
		{
			return Fail(context, HomeFailureReason.PlanFailed, "ActionSnapToAnchor 执行 SnapToPose 失败，AnchorId:" + AnchorId + "。", context.Blackboard.SelectedTargetUnitId, context.Blackboard.SelectedTargetPointId);
		}
		ActionNodeRuntimeUtility.ApplyResolvedLocationSorting(host, location, "ActionSnapToAnchorNode");
		ActionNodeRuntimeUtility.WriteResolvedLocationToBlackboard(context.Blackboard, location);
		return HomeGraphNodeStatus.Success;
	}
}
}
