// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class WaitStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		IHomeVisitorMotionView view = context.View;
		view.SetIdleAnim();
		view.SetAnimTrigger(context.SpotData.AnimParam);
		context.SetTime(0f);
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		float num = context.GetTime() + deltaTime;
		HomeVisitorSpotData spotData = context.SpotData;
		context.SetTime(num);
		if (num >= spotData.StayTime)
		{
			context.ChangeState(HomeVisitorState.ExitSpot);
		}
	}

	public void OnExit(IStateContext context)
	{
	}
}
}
