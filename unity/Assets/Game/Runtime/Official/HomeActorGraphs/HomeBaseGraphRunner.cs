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
public abstract class HomeBaseGraphRunner<TGraph> where TGraph : NodeGraph
{
	protected readonly HomeGraphExecutionContext mContext;

	protected readonly TGraph mGraph;

	private readonly IHomeEnvironmentManager mHomeEnvironmentManager;

	private readonly HomeGraphDebugRuntimeSnapshot mReusableDebugSnapshot = new HomeGraphDebugRuntimeSnapshot();

	private int mLastFailureNodeId = -1;

	public bool IsRunning { get; private set; }

	protected HomeBaseGraphRunner(TGraph graph, HomeGraphExecutionContext context, IHomeEnvironmentManager homeEnvironmentManager)
	{
		mGraph = graph ?? throw new ArgumentNullException("graph");
		mContext = context ?? throw new ArgumentNullException("context");
		mHomeEnvironmentManager = homeEnvironmentManager;
	}

	public virtual void Start()
	{
		IsRunning = true;
		mContext.RuntimeStateStore.ClearAll();
		OnAfterStartReset();
		mContext.CurrentTickIndex = 0;
		mContext.CurrentTickElapsedTime = 0f;
		SyncTimeContextFromEnvironment();
	}

	public virtual void Stop()
	{
		IsRunning = false;
		mContext.RuntimeStateStore.ClearAll();
	}

	public virtual void Abort()
	{
		IsRunning = false;
		mContext.RuntimeStateStore.ClearAll();
	}

	protected virtual void OnAfterStartReset()
	{
	}

	protected abstract HomeGraphNodeBase GetRootNode();

	protected TNode FindNodeById<TNode>(int nodeId) where TNode : HomeGraphNodeBase
	{
		if ((Object)(object)mGraph == (Object)null || mGraph.nodes == null)
		{
			return null;
		}
		foreach (Node node in mGraph.nodes)
		{
			if (node is TNode val && val.NodeId == nodeId)
			{
				return val;
			}
		}
		return null;
	}

	public HomeGraphNodeStatus Tick()
	{
		if (!IsRunning)
		{
			return HomeGraphNodeStatus.Failure;
		}
		HomeGraphNodeBase rootNode = GetRootNode();
		if ((Object)(object)rootNode == (Object)null)
		{
			IsRunning = false;
			return HomeGraphNodeStatus.Failure;
		}
		SyncTimeContextFromEnvironment();
		mContext.CurrentTickFailureInfo = null;
		HomeGraphNodeStatus homeGraphNodeStatus = mContext.ExecuteNode(rootNode);
		FinalizeFailureInfoForFailureResult(homeGraphNodeStatus);
		mContext.CurrentTickIndex++;
		AccumulateTickElapsedFromEnvironment();
		if (homeGraphNodeStatus != HomeGraphNodeStatus.Running)
		{
			IsRunning = false;
		}
		return homeGraphNodeStatus;
	}

	private void SyncTimeContextFromEnvironment()
	{
		if (mHomeEnvironmentManager == null)
		{
			mContext.CurrentTime = default;
			mContext.CurrentDay = 0;
			mContext.CurrentRuntimeTime = 0f;
		}
		else
		{
			mContext.CurrentTime = mHomeEnvironmentManager.StageHomeDayTime;
			mContext.CurrentDay = ((mHomeEnvironmentManager.HomeDateTime != null) ? mHomeEnvironmentManager.HomeDateTime.TotalDays : 0);
			mContext.CurrentRuntimeTime = mHomeEnvironmentManager.HomeRuntimeSeconds;
		}
	}

	private void AccumulateTickElapsedFromEnvironment()
	{
		if (mHomeEnvironmentManager != null)
		{
			mContext.CurrentTickElapsedTime += mHomeEnvironmentManager.PlayableDeltaTime;
		}
	}

	[Conditional("UNITY_EDITOR")]
	private void PublishDebugSnapshot(HomeGraphNodeStatus lastResult)
	{
		if (mContext?.Blackboard != null && !((Object)(object)mGraph == (Object)null))
		{
			UpdateLastFailureNode(lastResult, mContext.CurrentExecutingNodeId);
			HomeGraphDebugRuntimeSnapshot homeGraphDebugRuntimeSnapshot = mReusableDebugSnapshot;
			mContext.RuntimeStateStore.FillRunningNodeIds(homeGraphDebugRuntimeSnapshot.RunningNodeIds);
			mContext.RuntimeStateStore.FillNodeStates(homeGraphDebugRuntimeSnapshot.NodeStates);
			homeGraphDebugRuntimeSnapshot.ActorId = mContext.Blackboard.ActorId;
			homeGraphDebugRuntimeSnapshot.ActorType = mContext.Blackboard.ActorType;
			homeGraphDebugRuntimeSnapshot.GraphType = mContext.GraphType;
			homeGraphDebugRuntimeSnapshot.GraphName = ((Object)mGraph).name;
			homeGraphDebugRuntimeSnapshot.GraphInstanceId = ((Object)mGraph).GetInstanceID();
			homeGraphDebugRuntimeSnapshot.IsRunning = IsRunning;
			homeGraphDebugRuntimeSnapshot.CurrentExecutingNodeId = mContext.CurrentExecutingNodeId;
			homeGraphDebugRuntimeSnapshot.LastFailureNodeId = mLastFailureNodeId;
			homeGraphDebugRuntimeSnapshot.LastTickResult = lastResult;
			homeGraphDebugRuntimeSnapshot.CurrentTickIndex = mContext.CurrentTickIndex;
			homeGraphDebugRuntimeSnapshot.CurrentTickElapsedTime = mContext.CurrentTickElapsedTime;
			homeGraphDebugRuntimeSnapshot.CurrentTime = mContext.CurrentTime;
			homeGraphDebugRuntimeSnapshot.CurrentRuntimeTime = mContext.CurrentRuntimeTime;
			homeGraphDebugRuntimeSnapshot.Blackboard = mContext.Blackboard;
		}
	}

	private void UpdateLastFailureNode(HomeGraphNodeStatus lastResult, int currentNodeId)
	{
		switch (lastResult)
		{
		case HomeGraphNodeStatus.Failure:
		{
			HomeGraphFailureInfo currentTickFailureInfo = mContext.CurrentTickFailureInfo;
			if (currentTickFailureInfo != null && currentTickFailureInfo.NodeId >= 0)
			{
				mLastFailureNodeId = currentTickFailureInfo.NodeId;
			}
			else
			{
				mLastFailureNodeId = currentNodeId;
			}
			break;
		}
		case HomeGraphNodeStatus.Success:
			mLastFailureNodeId = -1;
			break;
		}
	}

	private string ResolveNodeName(int nodeId)
	{
		if (mGraph?.nodes == null)
		{
			return string.Empty;
		}
		foreach (Node node in mGraph.nodes)
		{
			if ((Object)(object)node != (Object)null && node.NodeId == nodeId)
			{
				return ((object)node).GetType().Name;
			}
		}
		return string.Empty;
	}

	private void FinalizeFailureInfoForFailureResult(HomeGraphNodeStatus result)
	{
		if (result == HomeGraphNodeStatus.Failure)
		{
			if (mContext.CurrentTickFailureInfo == null)
			{
				mContext.CurrentTickFailureInfo = new HomeGraphFailureInfo
				{
					GraphType = mContext.GraphType,
					Reason = HomeFailureReason.PlanFailed,
					NodeId = mContext.CurrentExecutingNodeId,
					NodeName = ResolveNodeName(mContext.CurrentExecutingNodeId),
					Detail = "节点返回 Failure，但未显式记录失败原因。",
					FailedUnitId = string.Empty,
					FailedPointId = string.Empty,
					TickIndex = mContext.CurrentTickIndex,
					RuntimeTime = mContext.CurrentRuntimeTime
				};
			}
			mContext.Blackboard?.SetLastFailure(mContext.CurrentTickFailureInfo);
		}
	}
}
}
