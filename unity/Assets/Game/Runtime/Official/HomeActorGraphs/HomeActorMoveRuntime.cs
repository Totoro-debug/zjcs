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
public sealed class HomeActorMoveRuntime
{
	private struct ActiveMoveRequest
	{
		public int RequestId;

		public HomeActorMoveRequest Request;

		public int CurrentWaypointIndex;
	}

	private const float kMinStopDistance = 0.001f;

	private const float kMinFacingDeltaX = 0.0001f;

	private readonly IHomeActorExecutionRuntimeContext mContext;

	private ActiveMoveRequest? mActiveMoveRequest;

	private int mNextRequestId;

	public HomeActorMoveRuntime(IHomeActorExecutionRuntimeContext context)
	{
		mContext = context;
	}

	public HomeAsyncRequestStartResult BeginMove(HomeActorMoveRequest request)
	{

		bool enabled = false;
		if (request == null || request.Waypoints == null || request.Waypoints.Count <= 0)
		{

			Debug.LogWarning("Official HomeActorMoveRuntime.BeginMove");
			return HomeAsyncRequestStartResult.Rejected(HomeFailureReason.TargetInvalid);
		}
		if (mActiveMoveRequest.HasValue)
		{

			Debug.LogWarning("Official HomeActorMoveRuntime.BeginMove");
			return HomeAsyncRequestStartResult.Rejected(HomeFailureReason.ActorBusy);
		}
		int requestId = ++mNextRequestId;
		mActiveMoveRequest = new ActiveMoveRequest
		{
			RequestId = requestId,
			Request = request,
			CurrentWaypointIndex = 0
		};
		return HomeAsyncRequestStartResult.Accepted(requestId);
	}

	public HomeAsyncRequestStatus PollMove(int requestId)
	{
		if (!mActiveMoveRequest.HasValue)
		{
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure, HomeFailureReason.NavigationAborted);
		}
		ActiveMoveRequest value = mActiveMoveRequest.Value;
		if (value.RequestId != requestId)
		{
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure, HomeFailureReason.NavigationAborted);
		}
		HomeAsyncRequestState homeAsyncRequestState = AdvanceMove(value.Request, ref value.CurrentWaypointIndex);
		if (homeAsyncRequestState == HomeAsyncRequestState.Running)
		{
			mActiveMoveRequest = value;
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Running);
		}
		mActiveMoveRequest = null;
		if (homeAsyncRequestState == HomeAsyncRequestState.Success)
		{
			return new HomeAsyncRequestStatus(HomeAsyncRequestState.Success);
		}
		return new HomeAsyncRequestStatus(HomeAsyncRequestState.Failure, HomeFailureReason.NavigationAborted);
	}

	public void AbortMove(int requestId)
	{
		if (mActiveMoveRequest.HasValue && mActiveMoveRequest.Value.RequestId == requestId)
		{
			mActiveMoveRequest = null;
		}
	}

	public void Cleanup()
	{
		mActiveMoveRequest = null;
	}

	public bool TrySnapToPos(Vector3 worldPosition)
	{
		Transform actorTransform = mContext.ActorTransform;
		if ((Object)(object)actorTransform == (Object)null)
		{

			Debug.LogWarning("Official HomeActorMoveRuntime.TrySnapToPos");
			return false;
		}
		Vector3 localPosition = actorTransform.localPosition;
		actorTransform.localPosition = worldPosition;
		UpdateFacingByDeltaX(actorTransform, worldPosition.x - localPosition.x);
		return true;
	}

	public void SetDirection(HorizontalDir direction)
	{
		Transform actorTransform = mContext.ActorTransform;
		if (!((Object)(object)actorTransform == (Object)null))
		{
			Vector3 localScale = actorTransform.localScale;
			float num = Mathf.Abs(localScale.x);
			localScale.x = ((direction == HorizontalDir.Left) ? (0f - num) : num);
			actorTransform.localScale = localScale;
		}
	}

	private HomeAsyncRequestState AdvanceMove(HomeActorMoveRequest request, ref int currentWaypointIndex)
	{
		int count = request.Waypoints.Count;
		if (count <= 0)
		{
			return HomeAsyncRequestState.Success;
		}
		while (currentWaypointIndex < count)
		{
			float stopDistance = Mathf.Max(0.001f, (request.StopDistance > 0f) ? request.StopDistance : 0.05f);
			float moveSpeed = mContext.ResolveMoveSpeed(request.RouteMoveSpeed);
			HomeAsyncRequestState homeAsyncRequestState = AdvanceTowardsWaypoint(request.Waypoints[currentWaypointIndex], stopDistance, moveSpeed);
			if (homeAsyncRequestState != HomeAsyncRequestState.Success)
			{
				return homeAsyncRequestState;
			}
			currentWaypointIndex++;
		}
		return HomeAsyncRequestState.Success;
	}

	private HomeAsyncRequestState AdvanceTowardsWaypoint(Vector3 targetPosition, float stopDistance, float moveSpeed)
	{
		Transform actorTransform = mContext.ActorTransform;
		if ((Object)(object)actorTransform == (Object)null)
		{
			return HomeAsyncRequestState.Failure;
		}
		Vector3 localPosition = actorTransform.localPosition;
		Vector2 val = new Vector2(localPosition.x, localPosition.y);
		Vector2 val2 = new Vector2(targetPosition.x, targetPosition.y);
		if (Vector2.Distance(val, val2) <= stopDistance)
		{
			actorTransform.localPosition = targetPosition;
			return HomeAsyncRequestState.Success;
		}
		float num = Mathf.Max(0f, mContext.ActorPlayableDeltaTime);
		Vector2 val3 = Vector2.MoveTowards(val, val2, Mathf.Max(0f, moveSpeed * num));
		actorTransform.localPosition = new Vector3(val3.x, val3.y, targetPosition.z);
		UpdateFacingByDeltaX(actorTransform, val3.x - val.x);
		if (!(Vector2.Distance(val3, val2) <= stopDistance))
		{
			return HomeAsyncRequestState.Running;
		}
		return HomeAsyncRequestState.Success;
	}

	private static void UpdateFacingByDeltaX(Transform transform, float deltaX)
	{
		if (!(Mathf.Abs(deltaX) <= 0.0001f))
		{
			Vector3 localScale = transform.localScale;
			float num = Mathf.Abs(localScale.x);
			localScale.x = ((deltaX > 0f) ? num : (0f - num));
			transform.localScale = localScale;
		}
	}
}
}
