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
public sealed class HomeTimedBehaviourSegment
{
	public string SegmentId;

	public HomeDayTime BeginTime;

	public HomeDayTime EndTime;

	public List<HomeWeightedBehaviourReference> WeightedBehaviours = new List<HomeWeightedBehaviourReference>();

	public List<HomeBehaviourFrequencyLimit> FrequencyLimits = new List<HomeBehaviourFrequencyLimit>();

	public bool Contains(HomeDayTime time)
	{
		if (BeginTime == EndTime)
		{
			return true;
		}
		if (BeginTime < EndTime)
		{
			if (time >= BeginTime)
			{
				return time < EndTime;
			}
			return false;
		}
		if (!(time >= BeginTime))
		{
			return time < EndTime;
		}
		return true;
	}

	public bool HasWeightedCandidates()
	{
		List<HomeWeightedBehaviourReference> weightedBehaviours = WeightedBehaviours;
		if (weightedBehaviours != null)
		{
			return weightedBehaviours.Count > 0;
		}
		return false;
	}
}
}
