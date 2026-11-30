// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public enum HomeFailureReason
{
	None,
	RequestError,
	NoCandidateUnit,
	NoCandidatePoint,
	TargetInvalid,
	PlanFailed,
	NavigationAborted,
	LostTargetPoint,
	ActorBusy,
	RenderRuleBookInValid
}
}
