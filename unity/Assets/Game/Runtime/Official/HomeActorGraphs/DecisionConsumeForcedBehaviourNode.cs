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
[CreateNodeMenu("行为节点/消费强制行为")]
[NodeTint("#2D8F5B")]
[NodeWidth(380)]
public sealed class DecisionConsumeForcedBehaviourNode : HomeDecisionNodeBase
{
	[Input(ShowBackingValue.Unconnected, ConnectionType.Multiple, TypeConstraint.None, false, FlowConnectionType.Branch, connectionType = ConnectionType.Override, flowConnectionType = FlowConnectionType.Branch)]
	public NodePort Input;

	public override HomeGraphNodeStatus Tick(HomeGraphExecutionContext context)
	{
		HomeActorBlackboard blackboard = context.Blackboard;
		if (blackboard == null)
		{
			return Fail(context, HomeFailureReason.RequestError, "黑板为空。");
		}
		if (!blackboard.HasForcedNextBehaviour)
		{
			return HomeGraphNodeStatus.Failure;
		}
		string forcedNextBehaviourId = blackboard.ForcedNextBehaviourId;
		if (string.IsNullOrEmpty(forcedNextBehaviourId))
		{
			blackboard.ClearForcedNextBehaviour();
			return HomeGraphNodeStatus.Failure;
		}
		if (!blackboard.BehaviourCatalog.TryGetDefinition(forcedNextBehaviourId, out var definition))
		{
			blackboard.ClearForcedNextBehaviour();
			return Fail(context, HomeFailureReason.RequestError, "强制行为 BehaviourId:" + forcedNextBehaviourId + " 在行为目录中未找到定义。");
		}
		blackboard.SelectedBehaviourId = definition.BehaviourId;
		if (definition.TryGetDirectActionGraphProxy(out var actionGraphProxy))
		{
			blackboard.SelectedActionGraphProxy = actionGraphProxy;
			blackboard.ClearCurrentSelectedTarget();
		}
		else
		{
			blackboard.SelectedActionGraphProxy = null;
		}
		blackboard.PlannedDurationSeconds = Math.Max(0, definition.GetRandomDuration(context.ServiceCenter.RandomRange));
		blackboard.SelectedSegmentId = string.Empty;
		blackboard.SelectedFrequencySegmentKey = string.Empty;
		blackboard.SelectedFrequencyDay = 0;
		blackboard.ClearForcedNextBehaviour();
		return HomeGraphNodeStatus.Success;
	}
}
}
