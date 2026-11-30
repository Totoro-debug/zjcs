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
[CreateNodeMenu("行为节点/等待并续留")]
[NodeTint("#2D8F5B")]
[NodeWidth(260)]
public sealed class ActionWaitAndKeepNode : HomeActionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Main)]
	public NodePort Input;

	public bool ExitWhenPreviewFailed = true;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeNodeRuntimeState state = ActionNodeRuntimeUtility.GetState(context, NodeId);
		if (context.Blackboard.IsCurrentActionForceFinishing)
		{
			return ActionNodeRuntimeUtility.ExitForceFinishingSustainWait(context, NodeId, state);
		}
		if (!state.IsRunning)
		{
			state.RuntimeStartSeconds = ActionNodeRuntimeUtility.ResolveRuntimeTime(context);
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		float num = ((context.Blackboard.PlannedDurationSeconds < 0) ? 0f : ((float)context.Blackboard.PlannedDurationSeconds));
		if (ActionNodeRuntimeUtility.ResolveRuntimeTime(context) - state.RuntimeStartSeconds < num)
		{
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		return TryKeep(context, ref state);
	}

	private HomeGraphNodeStatus TryKeep(HomeGraphExecutionContext context, ref HomeNodeRuntimeState state)
	{
		HomeActorBlackboard blackboard = context.Blackboard;
		HomeRuntimeBindingSnapshot snapshot = context.Snapshot;
		bool flag = !string.IsNullOrEmpty(blackboard.SelectedFrequencySegmentKey);
		HomeActorBehaviourFrequencyData frequencyData = (flag ? blackboard.FrequencyData : null);
		bool enableFrequencyLimit = flag && HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(context.ServiceCenter.IsPlaying, context.ServiceCenter.MainPlayerNaturalTimeLimited);
		if (!HomeTimedBehaviourSelector.TrySelect(selectionContext: new HomeTimedBehaviourSelectionContext(HomeGraphScheduleData.Wrap(context.ServiceCenter.HomeData), new HomeSchedulePointSelection(snapshot), frequencyData, context.CurrentDay, enableFrequencyLimit, context.ServiceCenter.RandomRange, blackboard), catalog: blackboard.BehaviourCatalog, currentTime: context.CurrentTime, result: out var result))
		{
			if (ExitWhenPreviewFailed)
			{
				ActionNodeRuntimeUtility.ClearState(context, NodeId);
				return HomeGraphNodeStatus.Success;
			}
			ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
			return HomeGraphNodeStatus.Running;
		}
		if (!string.Equals(result.Definition.BehaviourId, blackboard.SelectedBehaviourId, StringComparison.Ordinal))
		{
			ActionNodeRuntimeUtility.ClearState(context, NodeId);
			return HomeGraphNodeStatus.Success;
		}
		blackboard.PlannedDurationSeconds = Math.Max(0, result.Definition.GetRandomDuration(context.ServiceCenter.RandomRange));
		if (flag)
		{
			blackboard.SelectedSegmentId = result.SegmentId;
			blackboard.SelectedFrequencySegmentKey = result.FrequencySegmentKey;
			blackboard.SelectedFrequencyDay = context.CurrentDay;
			HomeBehaviourFrequencyLimiter.RecordSelection(blackboard, context.CurrentDay, result.FrequencySegmentKey, result.Definition.BehaviourId);
		}
		state.RuntimeStartSeconds = ActionNodeRuntimeUtility.ResolveRuntimeTime(context);
		ActionNodeRuntimeUtility.MarkRunning(context, NodeId, ref state);
		return HomeGraphNodeStatus.Running;
	}
}
}
