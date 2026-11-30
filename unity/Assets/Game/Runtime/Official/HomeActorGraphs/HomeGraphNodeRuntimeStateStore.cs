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
public sealed class HomeGraphNodeRuntimeStateStore
{
	private readonly Dictionary<int, HomeNodeRuntimeState> mNodeStates = new Dictionary<int, HomeNodeRuntimeState>();

	public HomeNodeRuntimeState GetState(int nodeId)
	{
		if (mNodeStates.TryGetValue(nodeId, out var value))
		{
			return value;
		}
		return HomeNodeRuntimeState.Default;
	}

	public void SetState(int nodeId, HomeNodeRuntimeState state)
	{
		mNodeStates[nodeId] = state;
	}

	public void ClearState(int nodeId)
	{
		mNodeStates.Remove(nodeId);
	}

	public void ClearAll()
	{
		mNodeStates.Clear();
	}

	public HomeNodeRuntimeState GetOrCreateState(int nodeId)
	{
		if (!mNodeStates.TryGetValue(nodeId, out var value))
		{
			value = HomeNodeRuntimeState.Default;
			mNodeStates[nodeId] = value;
		}
		return value;
	}

	public bool IsNodeRunning(int nodeId, int currentTickIndex, int maxContinuousTicks = 1000)
	{
		if (!mNodeStates.TryGetValue(nodeId, out var value))
		{
			return false;
		}
		if (value.IsRunning)
		{
			return value.GetRunningDuration(currentTickIndex) < maxContinuousTicks;
		}
		return false;
	}

	public void FillRunningNodeIds(List<int> nodeIds)
	{
		if (nodeIds == null)
		{
			return;
		}
		nodeIds.Clear();
		foreach (KeyValuePair<int, HomeNodeRuntimeState> mNodeState in mNodeStates)
		{
			if (mNodeState.Value.IsRunning)
			{
				nodeIds.Add(mNodeState.Key);
			}
		}
	}

	[Obsolete("使用 FillNodeStates(Dictionary) 代替以避免不必要的 GC 分配。")]
	public Dictionary<int, HomeNodeRuntimeState> EnumerateStates()
	{
		Dictionary<int, HomeNodeRuntimeState> dictionary = new Dictionary<int, HomeNodeRuntimeState>();
		FillNodeStates(dictionary);
		return dictionary;
	}

	public void FillNodeStates(Dictionary<int, HomeNodeRuntimeState> nodeStates)
	{
		if (nodeStates == null)
		{
			return;
		}
		nodeStates.Clear();
		foreach (KeyValuePair<int, HomeNodeRuntimeState> mNodeState in mNodeStates)
		{
			nodeStates[mNodeState.Key] = mNodeState.Value;
		}
	}
}
}
