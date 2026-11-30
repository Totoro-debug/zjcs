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
public sealed class HomeActorChannelActionRuntime
{
	private struct ActiveChannelActionState
	{
		public int RequestId;

		public HomeActorChannelActionRequest Request;
	}

	private readonly IHomeActorExecutionRuntimeContext mContext;

	private HomeActionGraphRunner mActiveRunner;

	private HomeGraphNodeRuntimeStateStore mRuntimeStateStore;

	private ActiveChannelActionState mActiveChannelAction;

	private IHomeActionGraphOperationHandle mActionGraphOperationHandle;

	private int mNextRequestId;

	public HomeActorChannelActionRuntime(IHomeActorExecutionRuntimeContext context)
	{
		mContext = context;
	}

	public HomeAsyncRequestStartResult BeginChannelAction(HomeActorChannelActionRequest request)
	{
		AssetGuidProxy<ScriptableObject> actionGraphProxy = request.ActionGraphProxy;
		if (actionGraphProxy == null || !actionGraphProxy.IsValid)
		{
			return HomeAsyncRequestStartResult.Rejected(HomeFailureReason.TargetInvalid);
		}
		HomeActorBlackboard actorBlackboard = mContext.ActorBlackboard;
		IHomeBehaviourServiceCenter executionBehaviourServiceCenter = mContext.ExecutionBehaviourServiceCenter;
		IHomeActorGraphLoader executionResourceLoader = mContext.ExecutionResourceLoader;
		if (actorBlackboard == null || executionBehaviourServiceCenter == null || executionResourceLoader == null)
		{

			Debug.LogError("Official HomeActorChannelActionRuntime.BeginChannelAction");
			return HomeAsyncRequestStartResult.Rejected(HomeFailureReason.PlanFailed);
		}
		if (mActiveRunner != null)
		{
			return HomeAsyncRequestStartResult.Rejected(HomeFailureReason.ActorBusy);
		}
		mActionGraphOperationHandle?.Release(tryUnloadAsset: true);
		mActionGraphOperationHandle = executionResourceLoader.LoadActionGraph(request.ActionGraphProxy.AssetGuid);
		HomeActionGraph result = mActionGraphOperationHandle.Result;
		if ((Object)(object)result == (Object)null)
		{
			Cleanup();
			return HomeAsyncRequestStartResult.Rejected(HomeFailureReason.TargetInvalid);
		}
		mRuntimeStateStore = new HomeGraphNodeRuntimeStateStore();
		mActiveRunner = new HomeActionGraphRunner(result, actorBlackboard, executionBehaviourServiceCenter, mRuntimeStateStore);
		mActiveRunner.Start();
		mActiveChannelAction = new ActiveChannelActionState
		{
			RequestId = ++mNextRequestId,
			Request = request
		};
		return HomeAsyncRequestStartResult.Accepted(mActiveChannelAction.RequestId);
	}

	public HomeAsyncRequestStatus PollChannelAction(int requestId)
	{
		if (mActiveRunner == null || mActiveChannelAction.RequestId != requestId)
		{
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure, HomeFailureReason.NavigationAborted);
		}
		switch (mActiveRunner.Tick())
		{
		case HomeGraphNodeStatus.Running:
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Running);
		case HomeGraphNodeStatus.Success:
			mContext.OnChannelActionSucceeded(mActiveChannelAction.Request);
			Cleanup();
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Success);
		default:
			mActiveRunner.RollbackInterruptedPresentation();
			Cleanup();
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure, HomeFailureReason.NavigationAborted);
		}
	}

	public void AbortChannelAction(int requestId)
	{
		if (mActiveRunner != null && mActiveChannelAction.RequestId == requestId)
		{
			HomeActionGraphRunner homeActionGraphRunner = mActiveRunner;
			mActiveRunner = null;
			mActiveChannelAction = default;
			homeActionGraphRunner.Abort();
			Cleanup();
		}
	}

	public void Cleanup()
	{
		mActiveRunner = null;
		mRuntimeStateStore = null;
		mActionGraphOperationHandle?.Release(tryUnloadAsset: true);
		mActionGraphOperationHandle = null;
		mActiveChannelAction = default;
	}
}
}
