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
[CreateNodeMenu("行为节点/应用渲染预设")]
[NodeTint("#2D8F5B")]
[NodeWidth(300)]
public sealed class ActionApplyRenderPresetNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	[HomeReferenceSelector(HomeReferenceKind.ActorRenderPresetId, true, false)]
	public string PresetId;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (string.IsNullOrEmpty(PresetId))
		{
			return Fail(context, HomeFailureReason.RequestError, "ActionApplyRenderPreset 缺少 PresetId");
		}
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionApplyRenderPreset 无法获取执行宿主。");
		}
		HomeServiceResult<HomeActorRenderState> homeServiceResult = context.ServiceCenter.ActorRenderStateService.ResolvePresetState(PresetId);
		if (!homeServiceResult.IsSuccess)
		{
			return Fail(context, (homeServiceResult.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeServiceResult.FailureReason, "ActionApplyRenderPreset 解析预设失败，PresetId:" + PresetId + "。");
		}
		if (!homeServiceResult.Value.IsValid)
		{
			return HomeGraphNodeStatus.Success;
		}
		if (!host.TryApplyRenderState(homeServiceResult.Value))
		{
			return Fail(context, HomeFailureReason.PlanFailed, "ActionApplyRenderPreset 应用预设失败，PresetId:" + PresetId + "。");
		}
		return HomeGraphNodeStatus.Success;
	}
}
}
