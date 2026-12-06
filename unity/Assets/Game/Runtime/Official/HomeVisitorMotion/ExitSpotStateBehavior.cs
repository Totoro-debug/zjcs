// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class ExitSpotStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		context.SetTime(0f);
		HomeVisitorSpotData spotData = context.SpotData;
		if (spotData.NeedTransition)
		{
			Vector3 roadPosByPos = context.SpotManager.GetRoadPosByPos(spotData.PosWithOffset);
			context.View.LookAt(roadPosByPos);
			context.View.SetWalkAnim();
		}
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		HomeVisitorSpotData spotData = context.SpotData;
		if ((Object)(object)spotData == (Object)null || !spotData.NeedTransition)
		{
			context.ChangeState(HomeVisitorState.ThinkMove);
			return;
		}
		Vector3 roadPosByPos = context.SpotManager.GetRoadPosByPos(spotData.PosWithOffset);
		if (context.TransitionToTargetPos(spotData.TargetPos, roadPosByPos, deltaTime, spotData.TransitionDuration))
		{
			context.ChangeState(HomeVisitorState.ThinkMove);
		}
	}

	public void OnExit(IStateContext context)
	{
		if (context.SpotData.NeedTransition)
		{
			context.View.ResetSortingOrder();
		}
		context.FreeSpot();
	}
}
}
