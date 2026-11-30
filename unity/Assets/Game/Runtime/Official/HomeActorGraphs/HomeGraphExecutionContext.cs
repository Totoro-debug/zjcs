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
public sealed class HomeGraphExecutionContext
{
	private readonly List<ActionEventData> mActiveActionEvents = new List<ActionEventData>();

	public HomeGraphType GraphType { get; }

	public HomeActorBlackboard Blackboard { get; }

	public IHomeBehaviourServiceCenter ServiceCenter { get; }

	public HomeRuntimeBindingSnapshot Snapshot => ServiceCenter.RuntimeBindingCacheService.GetSnapshot(Blackboard.BindingProfile);

	public HomeGraphNodeRuntimeStateStore RuntimeStateStore { get; }

	public int CurrentTickIndex { get; set; }

	public float CurrentTickElapsedTime { get; set; }

	public HomeDayTime CurrentTime { get; set; }

	public int CurrentDay { get; set; }

	public float CurrentRuntimeTime { get; set; }

	public int CurrentExecutingNodeId { get; set; }

	public HomeGraphFailureInfo CurrentTickFailureInfo { get; set; }

	private HomeGraphExecutionContext(HomeGraphType graphType, HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, HomeGraphNodeRuntimeStateStore runtimeStateStore)
	{
		GraphType = graphType;
		Blackboard = blackboard ?? throw new ArgumentNullException("blackboard");
		ServiceCenter = serviceCenter;
		RuntimeStateStore = runtimeStateStore ?? new HomeGraphNodeRuntimeStateStore();
	}

	public HomeGraphNodeStatus ExecuteNode(HomeGraphNodeBase node)
	{
		if ((Object)(object)node == (Object)null)
		{
			return HomeGraphNodeStatus.Failure;
		}
		CurrentExecutingNodeId = node.NodeId;
		return node.Tick(this);
	}

	internal void PublishActionEvent(ActionEventData data)
	{
		int num = FindActiveActionEventIndex(data.EventName);
		if (data.BoolParam)
		{
			if (num >= 0)
			{
				mActiveActionEvents[num] = data;
			}
			else
			{
				mActiveActionEvents.Add(data);
			}
		}
		else if (num >= 0)
		{
			mActiveActionEvents.RemoveAt(num);
		}
		ServiceCenter.ActionEventPublisher.Publish(data);
	}

	internal void RollbackActiveActionEvents()
	{
		while (mActiveActionEvents.Count > 0)
		{
			int index = mActiveActionEvents.Count - 1;
			ActionEventData actionEventData = mActiveActionEvents[index];
			mActiveActionEvents.RemoveAt(index);
			actionEventData.BoolParam = false;
			ServiceCenter.ActionEventPublisher.Publish(actionEventData);
		}
	}

	private int FindActiveActionEventIndex(string eventName)
	{
		int i = 0;
		for (int count = mActiveActionEvents.Count; i < count; i++)
		{
			if (string.Equals(mActiveActionEvents[i].EventName, eventName))
			{
				return i;
			}
		}
		return -1;
	}

	public static HomeGraphExecutionContext CreateDecisionContext(HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, HomeGraphNodeRuntimeStateStore runtimeStateStore)
	{
		return new HomeGraphExecutionContext(HomeGraphType.Decision, blackboard, serviceCenter, runtimeStateStore);
	}

	public static HomeGraphExecutionContext CreateActionContext(HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, HomeGraphNodeRuntimeStateStore runtimeStateStore)
	{
		return new HomeGraphExecutionContext(HomeGraphType.Action, blackboard, serviceCenter, runtimeStateStore);
	}
}
}
