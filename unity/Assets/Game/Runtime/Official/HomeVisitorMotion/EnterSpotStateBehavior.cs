// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class EnterSpotStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		context.SetTime(0f);
		HomeVisitorSpotData spotData = context.SpotData;
		if (spotData.NeedTransition)
		{
			context.View.LookAt(spotData.TargetPos);
			context.View.SetWalkAnim();
			if (spotData.OverrideSortingOrder)
			{
				context.View.SetSortingOrder(spotData.SortingOrder);
			}
		}
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		HomeVisitorSpotData spotData = context.SpotData;
		if ((Object)(object)spotData == (Object)null || !spotData.NeedTransition)
		{
			context.ChangeState(HomeVisitorState.Wait);
			return;
		}
		Vector3 roadPosByPos = context.SpotManager.GetRoadPosByPos(spotData.PosWithOffset);
		if (context.TransitionToTargetPos(roadPosByPos, spotData.TargetPos, deltaTime, spotData.TransitionDuration))
		{
			context.ChangeState(HomeVisitorState.Wait);
		}
	}

	public void OnExit(IStateContext context)
	{
	}
}
}
