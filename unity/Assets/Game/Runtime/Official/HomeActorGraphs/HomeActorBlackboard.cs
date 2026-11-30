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
public class HomeActorBlackboard : IHomeNavigatorActorState, IHomeScheduleFrequencyOwner
{
    long IHomeNavigatorActorState.ActorId => ActorId;
    HomeCharacterType IHomeNavigatorActorState.ActorType => ActorType;
    string IHomeNavigatorActorState.CurrentSpaceId => CurrentSpaceId;
    string IHomeNavigatorActorState.CurrentUnitId => CurrentUnitId;
    string IHomeNavigatorActorState.CurrentPointId => CurrentPointId;
    string IHomeNavigatorActorState.CurrentRouteNodeId => CurrentRouteNodeId;
    bool IHomeNavigatorActorState.HasCurrentTemporaryRouteEdgePosition => HasCurrentTemporaryRouteEdgePosition;
    HomeTemporaryRouteEdgePosition IHomeNavigatorActorState.CurrentTemporaryRouteEdgePosition => CurrentTemporaryRouteEdgePosition;

	private HomeActorBehaviourFrequencyData mFrequencyData;

	public long ActorId;

	public HomeCharacterType ActorType;

	public EHomeActorBindingProfile BindingProfile;

	public HomeActionBehaviourCatalog BehaviourCatalog;

	public string CurrentSpaceId;

	public string CurrentUnitId;

	public string CurrentPointId;

	public string CurrentRouteNodeId;

	public bool HasCurrentTemporaryRouteEdgePosition;

	public HomeTemporaryRouteEdgePosition CurrentTemporaryRouteEdgePosition;

	public string SelectedBehaviourId;

	public AssetGuidProxy<ScriptableObject> SelectedActionGraphProxy;

	public int PlannedDurationSeconds;

	public bool IsFirstBehaviourPending = true;

	public bool IsCurrentActionImmediateEntry;

	public bool IsCurrentActionForceFinishing;

	public bool HasForcedNextBehaviour;

	public string ForcedNextBehaviourId = string.Empty;

	public string SelectedTargetUnitId;

	public string SelectedTargetPointId;

	public string SelectedTargetSpaceId;

	public string SelectedSegmentId;

	public string SelectedFrequencySegmentKey;

	public int SelectedFrequencyDay;

	public HomeGraphFailureInfo LastFailureInfo;

	public HomeFailureReason LastFailureReason;

	public string LastFailedUnitId;

	public string LastFailedPointId;

	public HomeActorBehaviourFrequencyData FrequencyData => mFrequencyData;

	public void ClearDesiredSelection(bool clearTargets = true)
	{
		ClearCurrentDecisionResult();
		SelectedSegmentId = string.Empty;
		SelectedFrequencySegmentKey = string.Empty;
		SelectedFrequencyDay = 0;
		if (clearTargets)
		{
			ClearCurrentSelectedTarget();
		}
	}

	public void ClearCurrentDecisionResult()
	{
		SelectedBehaviourId = string.Empty;
		SelectedActionGraphProxy = null;
		SelectedSegmentId = string.Empty;
		SelectedFrequencySegmentKey = string.Empty;
		SelectedFrequencyDay = 0;
		PlannedDurationSeconds = 0;
	}

	public void ClearCurrentActionPlan()
	{
		SelectedActionGraphProxy = null;
		SelectedBehaviourId = string.Empty;
		SelectedTargetUnitId = string.Empty;
		SelectedTargetPointId = string.Empty;
		SelectedTargetSpaceId = string.Empty;
		SelectedSegmentId = string.Empty;
		SelectedFrequencySegmentKey = string.Empty;
		SelectedFrequencyDay = 0;
		PlannedDurationSeconds = 0;
		IsCurrentActionImmediateEntry = false;
		IsCurrentActionForceFinishing = false;
	}

	public void SetForcedNextBehaviour(string behaviourId)
	{
		HasForcedNextBehaviour = true;
		ForcedNextBehaviourId = behaviourId;
	}

	public void ClearForcedNextBehaviour()
	{
		HasForcedNextBehaviour = false;
		ForcedNextBehaviourId = string.Empty;
	}

	public void ClearCurrentSelectedTarget()
	{
		SelectedTargetUnitId = string.Empty;
		SelectedTargetPointId = string.Empty;
		SelectedTargetSpaceId = string.Empty;
	}

	public void SetCurrentStableUnitPoint(string spaceId, string unitId, string pointId)
	{
		CurrentSpaceId = spaceId ?? string.Empty;
		CurrentUnitId = unitId ?? string.Empty;
		CurrentPointId = pointId ?? string.Empty;
		CurrentRouteNodeId = string.Empty;
		ClearCurrentTemporaryRouteEdgePosition();
	}

	public void SetCurrentStableRouteNode(string spaceId, string routeNodeId)
	{
		CurrentSpaceId = spaceId ?? string.Empty;
		CurrentRouteNodeId = routeNodeId ?? string.Empty;
		CurrentUnitId = string.Empty;
		CurrentPointId = string.Empty;
		ClearCurrentTemporaryRouteEdgePosition();
	}

	public void SetCurrentTemporaryRouteEdgePosition(string spaceId, string endpointA, string endpointB, Vector3 worldPosition)
	{
		CurrentSpaceId = spaceId ?? string.Empty;
		CurrentUnitId = string.Empty;
		CurrentPointId = string.Empty;
		CurrentRouteNodeId = string.Empty;
		HasCurrentTemporaryRouteEdgePosition = true;
		CurrentTemporaryRouteEdgePosition = new HomeTemporaryRouteEdgePosition
		{
			SpaceId = (spaceId ?? string.Empty),
			EndpointA = (endpointA ?? string.Empty),
			EndpointB = (endpointB ?? string.Empty),
			WorldPosition = worldPosition
		};
	}

	public void ClearCurrentTemporaryRouteEdgePosition()
	{
		HasCurrentTemporaryRouteEdgePosition = false;
		CurrentTemporaryRouteEdgePosition = default;
	}

	public HomeActorBehaviourFrequencyData GetOrCreateFrequencyData()
	{
		if (mFrequencyData == null)
		{
			mFrequencyData = new HomeActorBehaviourFrequencyData();
		}
		return mFrequencyData;
	}

	public void ClearDecisionRoundTemporaryState()
	{
		ClearCurrentDecisionResult();
		ClearCurrentSelectedTarget();
	}

	public void SetLastFailure(HomeGraphFailureInfo failureInfo)
	{
		LastFailureInfo = failureInfo;
		if (failureInfo == null)
		{
			LastFailureReason = HomeFailureReason.None;
			LastFailedUnitId = string.Empty;
			LastFailedPointId = string.Empty;
		}
		else
		{
			LastFailureReason = failureInfo.Reason;
			LastFailedUnitId = failureInfo.FailedUnitId;
			LastFailedPointId = failureInfo.FailedPointId;
		}
	}

	public void ClearFailure()
	{
		LastFailureInfo = null;
		LastFailureReason = HomeFailureReason.None;
		LastFailedUnitId = string.Empty;
		LastFailedPointId = string.Empty;
	}
}
}
