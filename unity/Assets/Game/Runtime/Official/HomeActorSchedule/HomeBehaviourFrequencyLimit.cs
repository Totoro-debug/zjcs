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
public sealed class HomeBehaviourFrequencyLimit
{
	public string BehaviourId;

	public bool IsOpposite;

	[Min(0f)]
	public int Count;

	public bool ContainsBehaviour(string behaviourId)
	{
		if (!IsOpposite)
		{
			return string.Equals(behaviourId, BehaviourId, StringComparison.Ordinal);
		}
		return !string.Equals(behaviourId, BehaviourId, StringComparison.Ordinal);
	}
}
}
