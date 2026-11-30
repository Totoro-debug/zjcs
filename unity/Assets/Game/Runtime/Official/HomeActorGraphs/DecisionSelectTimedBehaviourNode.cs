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
[CreateNodeMenu("行为节点/选择时段行为")]
[NodeTint("#2D8F5B")]
[NodeWidth(420)]
public sealed class DecisionSelectTimedBehaviourNode : HomeDecisionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Input;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeRuntimeBindingSnapshot snapshot = context.Snapshot;
		if (!HomeTimedBehaviourSelector.TrySelect(selectionContext: new HomeTimedBehaviourSelectionContext(HomeGraphScheduleData.Wrap(context.ServiceCenter.HomeData), new HomeSchedulePointSelection(snapshot), context.Blackboard.FrequencyData, context.CurrentDay, HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(context.ServiceCenter.IsPlaying, context.ServiceCenter.MainPlayerNaturalTimeLimited), context.ServiceCenter.RandomRange, context.Blackboard), catalog: context.Blackboard.BehaviourCatalog, currentTime: context.CurrentTime, result: out var result))
		{
			return HomeGraphNodeStatus.Failure;
		}
		WriteSelectionResult(context.Blackboard, result, context.CurrentDay, context.ServiceCenter.RandomRange);
		return HomeGraphNodeStatus.Success;
	}

	private static void WriteSelectionResult(HomeActorBlackboard blackboard, HomeTimedBehaviourSelectionResult result, int currentDay, Func<int,int,int> range)
	{
		blackboard.SelectedBehaviourId = result.Definition.BehaviourId;
		blackboard.SelectedActionGraphProxy = null;
		blackboard.PlannedDurationSeconds = Math.Max(0, result.Definition.GetRandomDuration(range));
		blackboard.SelectedSegmentId = result.SegmentId;
		blackboard.SelectedFrequencySegmentKey = result.FrequencySegmentKey;
		blackboard.SelectedFrequencyDay = currentDay;
	}
}
}
