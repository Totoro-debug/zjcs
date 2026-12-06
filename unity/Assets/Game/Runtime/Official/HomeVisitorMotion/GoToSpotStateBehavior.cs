// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class GoToSpotStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		if ((Object)(object)context.SpotData != (Object)null)
		{
			context.View.LookAt(context.SpotData.TargetPos);
			context.View.SetWalkAnim();
		}
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		HomeVisitorSpotData spotData = context.SpotData;
		if ((Object)(object)spotData == (Object)null)
		{
			context.ChangeState(HomeVisitorState.ThinkMove);
			return;
		}
		float roadPercent = context.SpotManager.GetRoadPercent(spotData.PosWithOffset.x);
		if (context.MoveToTargetPosPercent(roadPercent, deltaTime))
		{
			context.ChangeState(HomeVisitorState.EnterSpot);
		}
	}

	public void OnExit(IStateContext context)
	{
	}
}
}
