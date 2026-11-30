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
[CreateNodeMenu("行为节点/播放动画")]
[NodeTint("#2D8F5B")]
[NodeWidth(280)]
public sealed class ActionPlayAnimationNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public string Trigger;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (string.IsNullOrEmpty(Trigger))
		{
			return Fail(context, HomeFailureReason.RequestError, "ActionPlayAnimation 缺少 Trigger。");
		}
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionPlayAnimation 无法获取执行宿主。");
		}
		if (!host.TryPlayAnimation(Trigger))
		{
			return Fail(context, HomeFailureReason.PlanFailed, "ActionPlayAnimation 播放失败，trigger:" + Trigger + "。");
		}
		return HomeGraphNodeStatus.Success;
	}
}
}
