// Current official timed-behaviour rules; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEnvironmentTime;
using Zjcs.Official.HomeEntityBindings;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeActorSchedule
{
[Serializable]
public sealed class HomeWeightedBehaviourReference
{
	public string BehaviourId;

	[Min(0f)]
	public int Weight = 1;
}
}
