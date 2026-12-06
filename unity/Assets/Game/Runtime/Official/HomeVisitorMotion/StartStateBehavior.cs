// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class StartStateBehavior : IStateBehavior
{
	public void OnEnter(IStateContext context)
	{
		context.FreeSpot();
	}

	public void OnUpdate(IStateContext context, float deltaTime)
	{
		HomeVisitorSpotManager spotManager = context.SpotManager;
		if (spotManager.TryOccupySpot(out var spotData))
		{
			context.SetSpotData(spotData);
			context.ChangeState(HomeVisitorState.GoToSpot);
		}
		else
		{
			context.SetTargetPosPercent(spotManager.GetRandomPosPercent());
			context.ChangeState(HomeVisitorState.FreeMove);
		}
	}

	public void OnExit(IStateContext context)
	{
	}
}
}
