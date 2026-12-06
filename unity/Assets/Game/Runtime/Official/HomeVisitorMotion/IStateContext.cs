// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public interface IStateContext
{
	IHomeVisitorMotionView View { get; }

	HomeVisitorSpotManager SpotManager { get; }

	HomeVisitorSpotData SpotData { get; }

	void SetSpotData(HomeVisitorSpotData spotData);

	float GetTargetPosPercent();

	void SetTargetPosPercent(float percent);

	float GetTime();

	void SetTime(float time);

	HomeVisitorState GetCurrentState();

	HomeVisitorState GetPreviousState();

	void ChangeState(HomeVisitorState newState);

	bool MoveToTargetPosPercent(float percent, float deltaTime);

	bool TransitionToTargetPos(Vector3 from, Vector3 to, float deltaTime, float duration);

	void FreeSpot();

	void MarkDisappeared();
}
}
