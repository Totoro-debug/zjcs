// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public enum EHomeNavigatorState
{
	Idle = 0,
	MovingOnRoute = 1,
	TraversingChannel = 3,
	Success = 4,
	Failure = 5
}
}
