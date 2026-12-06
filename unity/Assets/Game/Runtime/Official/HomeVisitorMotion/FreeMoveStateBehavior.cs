// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class FreeMoveStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		float targetPosPercent = context.GetTargetPosPercent();
		context.View.LookAt(context.SpotManager.GetPosByPercent(targetPosPercent));
		context.View.SetWalkAnim();
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		float targetPosPercent = context.GetTargetPosPercent();
		if (context.MoveToTargetPosPercent(targetPosPercent, deltaTime))
		{
			context.ChangeState(HomeVisitorState.ThinkMove);
		}
	}

	public void OnExit(IStateContext context)
	{
	}
}
}
