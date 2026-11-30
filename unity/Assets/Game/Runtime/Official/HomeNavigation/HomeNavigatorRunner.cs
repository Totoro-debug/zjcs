// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public sealed class HomeNavigatorRunner
{
	private HomeNavigatorPlan mPlan;

	private int mStepIndex;

	private int mCurrentSegmentIndex;

	private int mAppliedGraphPathIndex;

	private float mSegmentDistanceProgress;

	private EHomeNavigatorState mState;

	private HomeFailureReason mFailureReason;

	private int mChannelRequestId;

	private bool mWalkAnimationTriggered;

	private readonly IHomeActorNavigationExecutionHost mHost;

	private readonly HomeRuntimeBindingSnapshot mSnapshot;

	private readonly float mMoveSpeed;

	public HomeNavigatorRunner(IHomeActorNavigationExecutionHost host, HomeRuntimeBindingSnapshot snapshot, float moveSpeed)
	{
		mHost = host;
		mSnapshot = snapshot;
		mMoveSpeed = moveSpeed;
	}

	public bool StartUnitPoint(HomeNavigatorStartArgs args, out HomeFailureReason failureReason)
	{
		failureReason = HomeFailureReason.None;
		if (mState == EHomeNavigatorState.MovingOnRoute || mState == EHomeNavigatorState.TraversingChannel)
		{
			failureReason = HomeFailureReason.ActorBusy;
			return false;
		}
		if (mMoveSpeed <= 0f)
		{
			failureReason = HomeFailureReason.RequestError;
			return false;
		}
		if (!HomeNavigatorPlanner.TryBuildUnitPointPlan(mSnapshot, args, out mPlan, out failureReason))
		{
			return false;
		}
		if (mPlan.Steps.Count == 0)
		{
			mState = EHomeNavigatorState.Success;
			return true;
		}
		mStepIndex = 0;
		mCurrentSegmentIndex = -1;
		mAppliedGraphPathIndex = -1;
		mSegmentDistanceProgress = 0f;
		mChannelRequestId = 0;
		mFailureReason = HomeFailureReason.None;
		mWalkAnimationTriggered = false;
		EnterCurrentStep();
		return true;
	}

	public EHomeNavigatorState Tick(float deltaTime, out HomeFailureReason failureReason)
	{
		failureReason = HomeFailureReason.None;
		switch (mState)
		{
		case EHomeNavigatorState.MovingOnRoute:
			TickMove(deltaTime);
			break;
		case EHomeNavigatorState.TraversingChannel:
			TickTraverse();
			break;
		}
		failureReason = mFailureReason;
		return mState;
	}

	public void Abort()
	{
		if (mState == EHomeNavigatorState.TraversingChannel && mChannelRequestId > 0)
		{
			int requestId = mChannelRequestId;
			mChannelRequestId = 0;
			mHost.AbortChannelAction(requestId);
		}
		mState = EHomeNavigatorState.Idle;
		mPlan = null;
		mStepIndex = 0;
		mCurrentSegmentIndex = -1;
		mAppliedGraphPathIndex = -1;
		mSegmentDistanceProgress = 0f;
		mFailureReason = HomeFailureReason.None;
		mWalkAnimationTriggered = false;
	}

	public EHomeNavigatorState GetState()
	{
		return mState;
	}

	private void EnterCurrentStep()
	{
		if (mStepIndex >= mPlan.Steps.Count)
		{
			mState = EHomeNavigatorState.Success;
			return;
		}
		HomeNavigatorPlanStep homeNavigatorPlanStep = mPlan.Steps[mStepIndex];
		switch (homeNavigatorPlanStep.StepKind)
		{
		case EHomeNavigatorStepKind.MoveOnRoute:
			mState = EHomeNavigatorState.MovingOnRoute;
			mCurrentSegmentIndex = 0;
			mAppliedGraphPathIndex = -1;
			mSegmentDistanceProgress = 0f;
			mWalkAnimationTriggered = false;
			ApplyMoveGraphNodeSorting(homeNavigatorPlanStep.Move, 0);
			break;
		case EHomeNavigatorStepKind.TraverseChannel:
			mState = EHomeNavigatorState.TraversingChannel;
			BeginTraverseChannel(homeNavigatorPlanStep.Traverse.ChannelLink);
			break;
		}
	}

	private void TickMove(float deltaTime)
	{
		if (!mWalkAnimationTriggered)
		{
			mHost.TryPlayAnimation(mHost.MoveAnim);
			mWalkAnimationTriggered = true;
		}
		HomeNavigatorPlanStep homeNavigatorPlanStep = mPlan.Steps[mStepIndex];
		TickWaypointMove(homeNavigatorPlanStep.Move, deltaTime);
	}

	private void TickWaypointMove(HomeNavigatorMoveStep moveStep, float deltaTime)
	{
		List<Vector3> waypoints = moveStep.Waypoints;
		if (waypoints.Count == 0)
		{
			mFailureReason = HomeFailureReason.PlanFailed;
			mState = EHomeNavigatorState.Failure;
			return;
		}
		if (waypoints.Count == 1)
		{
			mHost.TrySnapToPos(waypoints[0]);
			ApplyMoveGraphNodeSorting(moveStep, 0);
			AdvanceToNextStep();
			return;
		}
		if (mCurrentSegmentIndex < 0)
		{
			mCurrentSegmentIndex = 0;
		}
		if (mCurrentSegmentIndex >= waypoints.Count - 1)
		{
			mHost.TrySnapToPos(waypoints[waypoints.Count - 1]);
			AdvanceToNextStep();
			return;
		}
		float num = mMoveSpeed * deltaTime;
		while (num > 0f && mCurrentSegmentIndex < waypoints.Count - 1)
		{
			Vector3 val = waypoints[mCurrentSegmentIndex];
			Vector3 val2 = waypoints[mCurrentSegmentIndex + 1];
			float num2 = Vector3.Distance(val, val2);
			if (num2 < 0.001f)
			{
				mCurrentSegmentIndex++;
				mSegmentDistanceProgress = 0f;
				ApplyMoveGraphNodeSorting(moveStep, mCurrentSegmentIndex);
				continue;
			}
			float num3 = num2 - mSegmentDistanceProgress;
			if (num >= num3)
			{
				num -= num3;
				mCurrentSegmentIndex++;
				mSegmentDistanceProgress = 0f;
				mHost.TrySnapToPos(val2);
				ApplyMoveGraphNodeSorting(moveStep, mCurrentSegmentIndex);
			}
			else
			{
				mSegmentDistanceProgress += num;
				float num4 = mSegmentDistanceProgress / num2;
				Vector3 worldPosition = Vector3.Lerp(val, val2, num4);
				mHost.TrySnapToPos(worldPosition);
				num = 0f;
			}
		}
		if (mCurrentSegmentIndex >= waypoints.Count - 1)
		{
			mHost.TrySnapToPos(waypoints[waypoints.Count - 1]);
			ApplyMoveGraphNodeSorting(moveStep, waypoints.Count - 1);
			AdvanceToNextStep();
		}
	}

	private void BeginTraverseChannel(HomeRuntimeChannelLink link)
	{
		HomeActorChannelActionRequest request = new HomeActorChannelActionRequest
		{
			ActorId = mHost.ActorId,
			ActorType = mHost.ActorType,
			ActionGraphProxy = link.ResolveTraversalActionGraphProxy(mHost.ActorType),
			ExitRouteNodeWorldPosition = link.ExitRouteNodeWorldPosition
		};
		HomeAsyncRequestStartResult homeAsyncRequestStartResult = mHost.BeginChannelAction(request);
		if (!homeAsyncRequestStartResult.IsAccepted)
		{
			mFailureReason = HomeFailureReason.PlanFailed;
			mState = EHomeNavigatorState.Failure;
			return;
		}
		ApplySortingDefinition(link.EntrySorting, "入口 RouteNode channel='" + link.ChannelId + "', fromSpace='" + link.FromSpaceId + "'");
		mChannelRequestId = homeAsyncRequestStartResult.RequestId;
	}

	private void TickTraverse()
	{
		if (mChannelRequestId <= 0)
		{
			mFailureReason = HomeFailureReason.PlanFailed;
			mState = EHomeNavigatorState.Failure;
			return;
		}
		HomeAsyncRequestStatus homeAsyncRequestStatus = mHost.PollChannelAction(mChannelRequestId);
		if (homeAsyncRequestStatus.State != HomeAsyncRequestState.Running)
		{
			mChannelRequestId = 0;
			if (homeAsyncRequestStatus.State == HomeAsyncRequestState.Success)
			{
				HomeNavigatorPlanStep homeNavigatorPlanStep = mPlan.Steps[mStepIndex];
				ApplySortingDefinition(homeNavigatorPlanStep.Traverse.ChannelLink.ExitSorting, "出口 RouteNode channel='" + homeNavigatorPlanStep.Traverse.ChannelLink.ChannelId + "', toSpace='" + homeNavigatorPlanStep.Traverse.ChannelLink.ToSpaceId + "'");
				AdvanceToNextStep();
			}
			else
			{
				mFailureReason = ((homeAsyncRequestStatus.FailureReason == HomeFailureReason.None) ? HomeFailureReason.PlanFailed : homeAsyncRequestStatus.FailureReason);
				mState = EHomeNavigatorState.Failure;
			}
		}
	}

	private void AdvanceToNextStep()
	{
		mStepIndex++;
		mWalkAnimationTriggered = false;
		EnterCurrentStep();
	}

	private void ApplyMoveGraphNodeSorting(HomeNavigatorMoveStep moveStep, int graphPathIndex)
	{
		if (graphPathIndex < 0 || graphPathIndex == mAppliedGraphPathIndex)
		{
			return;
		}
		mAppliedGraphPathIndex = graphPathIndex;
		int num = graphPathIndex - moveStep.GraphNodePathWaypointOffset;
		if (num < 0)
		{
			return;
		}

		if (moveStep.GraphNodePath == null || num >= moveStep.GraphNodePath.Count)
		{

			Debug.LogWarning("Official HomeNavigatorRunner.ApplyMoveGraphNodeSorting");
			return;
		}
		HomeRuntimeSpaceNavigationGraph homeRuntimeSpaceNavigationGraph = mSnapshot.TryGetSpaceNavigationGraph(moveStep.SpaceId);
		if (homeRuntimeSpaceNavigationGraph == null)
		{

			Debug.LogWarning("Official HomeNavigatorRunner.ApplyMoveGraphNodeSorting");
			return;
		}
		int num2 = moveStep.GraphNodePath[num];
		if (num2 < 0 || num2 >= homeRuntimeSpaceNavigationGraph.Nodes.Count)
		{

			Debug.LogWarning("Official HomeNavigatorRunner.ApplyMoveGraphNodeSorting");
		}
		else
		{
			ApplySortingDefinition(homeRuntimeSpaceNavigationGraph.Nodes[num2].Sorting, $"NavigationGraph node space='{moveStep.SpaceId}', graphNodeIndex={num2}");
		}
	}

	private void ApplySortingDefinition(HomeSortingDefinition sorting, string context)
	{
		if (sorting.TryBuildRenderState(out var state) && !mHost.TryApplyRenderState(state))
		{

			Debug.LogWarning("Official HomeNavigatorRunner.ApplySortingDefinition");
		}
	}
}
}
