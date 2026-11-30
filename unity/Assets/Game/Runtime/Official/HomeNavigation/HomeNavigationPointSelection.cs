// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public static class HomeNavigationPointSelection
{
public static HomeServiceResult<HomeTargetQueryResult> SelectUnitPoint(this HomeRuntimeBindingSnapshot snapshot, string behaviourTag)
	{
		foreach (HomeUnitBindingData unitBinding in snapshot.UnitBindings)
		{
			foreach (HomePointDefinition pointDefinition in unitBinding.UnitDefinition.PointDefinitions)
			{
				if (pointDefinition.TryGetActionGraphProxy(behaviourTag, out var actionGraphProxy))
				{
					return HomeServiceResult<HomeTargetQueryResult>.Success(new HomeTargetQueryResult
					{
						SpaceId = snapshot.GetUnitEffectiveSpaceId(unitBinding.UnitInstanceId),
						UnitId = unitBinding.UnitInstanceId,
						PointId = pointDefinition.PointId,
						ActionGraphProxy = actionGraphProxy
					});
				}
			}
		}
		return HomeServiceResult<HomeTargetQueryResult>.Failure(HomeFailureReason.NoCandidateUnit);
	}

public static HomeServiceResult<HomeTargetQueryResult> SelectReachableUnitPoint(this HomeRuntimeBindingSnapshot snapshot, string behaviourTag, IHomeNavigatorActorState blackboard)
	{
		bool flag = false;
		foreach (HomeUnitBindingData unitBinding in snapshot.UnitBindings)
		{
			foreach (HomePointDefinition pointDefinition in unitBinding.UnitDefinition.PointDefinitions)
			{
				if (pointDefinition.TryGetActionGraphProxy(behaviourTag, out var actionGraphProxy))
				{
					flag = true;
					string unitEffectiveSpaceId = snapshot.GetUnitEffectiveSpaceId(unitBinding.UnitInstanceId);
					HomeNavigatorStartArgs args = new HomeNavigatorStartArgs(blackboard.ActorId, blackboard.ActorType, blackboard.CurrentSpaceId, blackboard.CurrentUnitId, blackboard.CurrentPointId, blackboard.CurrentRouteNodeId, blackboard.HasCurrentTemporaryRouteEdgePosition, blackboard.CurrentTemporaryRouteEdgePosition, unitEffectiveSpaceId, unitBinding.UnitInstanceId, pointDefinition.PointId, 1f);
					if (HomeNavigatorPlanner.TryBuildUnitPointPlan(snapshot, args, out var _, out var _))
					{
						return HomeServiceResult<HomeTargetQueryResult>.Success(new HomeTargetQueryResult
						{
							SpaceId = unitEffectiveSpaceId,
							UnitId = unitBinding.UnitInstanceId,
							PointId = pointDefinition.PointId,
							ActionGraphProxy = actionGraphProxy
						});
					}
				}
			}
		}
		return HomeServiceResult<HomeTargetQueryResult>.Failure(flag ? HomeFailureReason.PlanFailed : HomeFailureReason.NoCandidateUnit);
	}
}
}
