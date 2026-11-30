// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public sealed class HomeNavigatorPlanStep
{
	public EHomeNavigatorStepKind StepKind;

	public HomeNavigatorMoveStep Move;

	public HomeNavigatorTraverseStep Traverse;
}
}
