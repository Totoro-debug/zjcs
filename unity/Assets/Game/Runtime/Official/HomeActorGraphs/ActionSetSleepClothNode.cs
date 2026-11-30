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
[CreateNodeMenu("行为节点/切换睡衣")]
[NodeTint("#2D8F5B")]
[NodeWidth(320)]
public sealed class ActionSetSleepClothNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host) || !(host is IHomeActorSleepExecutionHost homeActorSleepExecutionHost))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionSetSleepCloth 无法获取执行宿主。");
		}
		bool flag = homeActorSleepExecutionHost.NeedWearSleepCloth();
		if (homeActorSleepExecutionHost.IsWearingSleepCloth() == flag)
		{
			return HomeGraphNodeStatus.Success;
		}
		if (!homeActorSleepExecutionHost.SetSleepClothAppearance(flag))
		{
			return Fail(context, HomeFailureReason.PlanFailed, BuildFailureDetail(flag));
		}
		return HomeGraphNodeStatus.Success;
	}

	private string BuildFailureDetail(bool targetSleepClothState)
	{
		if (!targetSleepClothState)
		{
			return "ActionSetSleepCloth 切换常服外观失败。";
		}
		return "ActionSetSleepCloth 切换睡衣外观失败。";
	}
}
}
