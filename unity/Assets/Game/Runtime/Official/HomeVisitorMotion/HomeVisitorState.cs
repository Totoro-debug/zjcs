// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public enum HomeVisitorState
{
	None,
	TeleportAppear,
	TeleportDisappear,
	ThinkMove,
	FreeMove,
	GoToSpot,
	EnterSpot,
	Wait,
	ExitSpot
}
}
