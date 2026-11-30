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
[CreateNodeMenu("行为节点/透明渐变")]
[NodeTint("#2D8F5B")]
[NodeWidth(260)]
public sealed class ActionFadeNode : HomeActionNodeBase, IActionPresentationRollbackNode
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public float FromAlpha;

	public float ToAlpha = 1f;

	public float DurationSeconds;

	private const float kOpaqueAlpha = 1f;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		if (!ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			return Fail(context, HomeFailureReason.ActorBusy, "ActionFade 无法获取执行宿主。");
		}
		float num = ((DurationSeconds < 0f) ? 0f : (DurationSeconds * context.ServiceCenter.HomeEnvironmentManager.HomeTimeScaleRuntime));
		if (num <= 0f)
		{
			if (!host.TrySetFadeAlpha(ToAlpha))
			{
				return Fail(context, HomeFailureReason.PlanFailed, $"ActionFade 设置透明度失败，Alpha:{ToAlpha}。");
			}
			return HomeGraphNodeStatus.Success;
		}
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		if (!state.IsRunning)
		{
			state.RuntimeStartSeconds = ActionNodeRuntimeUtility.ResolveRuntimeTime(context);
			if (!host.TrySetFadeAlpha(FromAlpha))
			{
				return Fail(context, HomeFailureReason.PlanFailed, $"ActionFade 设置起始透明度失败，Alpha:{FromAlpha}。");
			}
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		float num2 = ActionNodeRuntimeUtility.ResolveRuntimeTime(context) - state.RuntimeStartSeconds;
		if (num2 < num)
		{
			float num3 = num2 / num;
			float num4 = Mathf.Lerp(FromAlpha, ToAlpha, num3);
			if (!host.TrySetFadeAlpha(num4))
			{
				return Fail(context, HomeFailureReason.PlanFailed, $"ActionFade 设置透明度失败，Alpha:{num4}。");
			}
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		if (!host.TrySetFadeAlpha(ToAlpha))
		{
			return Fail(context, HomeFailureReason.PlanFailed, $"ActionFade 设置透明度失败，Alpha:{ToAlpha}。");
		}
		ActionNodeRuntimeUtility.ClearState(context, NodeId);
		return HomeGraphNodeStatus.Success;
	}

	public void RollbackPresentation(HomeGraphExecutionContext context)
	{
		if (ActionNodeRuntimeUtility.TryGetExecutionHost(context, out var host))
		{
			host.TrySetFadeAlpha(1f);
		}
	}
}
}
