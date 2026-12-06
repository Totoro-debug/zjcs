// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class TeleportDisappearStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		context.SetTime(0f);
		context.View.PlayDisappearEffect();
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		float num = context.GetTime() + deltaTime;
		context.SetTime(num);
		if (num >= context.View.DisappearDuration)
		{
			context.MarkDisappeared();
		}
	}

	public void OnExit(IStateContext context)
	{
	}
}
}
