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
public class HomeActionGraphRunner : HomeBaseGraphRunner<HomeActionGraph>
{
    public HomeActionGraphRunner(HomeActionGraph graph, HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, HomeGraphNodeRuntimeStateStore runtimeStateStore) : base(graph, HomeGraphExecutionContext.CreateActionContext(blackboard, serviceCenter, runtimeStateStore), serviceCenter.HomeEnvironmentManager) {}

	private Dictionary<int, HomeNodeRuntimeState> mNodeStates = new Dictionary<int, HomeNodeRuntimeState>();

	public override void Stop()
	{
		AbortPendingRequests();
		mContext.RollbackActiveActionEvents();
		RollbackInterruptedPresentation();
		base.Stop();
	}

	public override void Abort()
	{
		AbortPendingRequests();
		mContext.RollbackActiveActionEvents();
		RollbackInterruptedPresentation();
		base.Abort();
	}

	protected override HomeGraphNodeBase GetRootNode()
	{
		return mGraph.RootNode;
	}

	private void AbortPendingRequests()
	{
		mContext.ServiceCenter.NavigatorService.Abort(mContext.Blackboard.ActorId, mContext.Blackboard.ActorType);
		mContext.RuntimeStateStore.FillNodeStates(mNodeStates);
		foreach (KeyValuePair<int, HomeNodeRuntimeState> mNodeState in mNodeStates)
		{
			if (mNodeState.Value.ActiveRequestId > 0 && FindNodeById<HomeActionNodeBase>(mNodeState.Key) is IActionMoveNode actionMoveNode)
			{
				actionMoveNode.AbortPendingRequest(mContext, mNodeState.Value);
			}
		}
	}

	internal void RollbackInterruptedPresentation()
	{
		if (mGraph.nodes == null)
		{
			return;
		}
		foreach (Node node in mGraph.nodes)
		{
			if (node is IActionPresentationRollbackNode actionPresentationRollbackNode)
			{
				actionPresentationRollbackNode.RollbackPresentation(mContext);
			}
		}
	}
}
}
