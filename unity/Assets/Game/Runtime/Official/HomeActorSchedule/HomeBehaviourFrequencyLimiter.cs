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
public static class HomeBehaviourFrequencyLimiter
{
	private const string kFallbackSegmentKeyPrefix = "segment_index_";

	public static string BuildSegmentKey(HomeTimedBehaviourSegment segment, int segmentIndex)
	{
		if (segment != null && !string.IsNullOrWhiteSpace(segment.SegmentId))
		{
			return segment.SegmentId;
		}
		return string.Format("{0}{1}", "segment_index_", Math.Max(0, segmentIndex));
	}

	public static bool CanSelect(HomeTimedBehaviourSegment segment, string segmentKey, string behaviourId, HomeActorBehaviourFrequencyData frequencyData, int currentDay, bool enableFrequencyLimit)
	{
		if (segment.FrequencyLimits.Count == 0)
		{
			return true;
		}
		if (string.IsNullOrEmpty(segmentKey) || string.IsNullOrEmpty(behaviourId))
		{
			return true;
		}
		if (!enableFrequencyLimit)
		{
			return true;
		}
		if (frequencyData == null)
		{
			return true;
		}
		foreach (HomeBehaviourFrequencyLimit frequencyLimit in segment.FrequencyLimits)
		{
			if (frequencyLimit != null && frequencyLimit.ContainsBehaviour(behaviourId))
			{
				return IsUnderLimit(frequencyData, currentDay, segmentKey, behaviourId, frequencyLimit);
			}
		}
		return true;
	}

	public static void RecordSelection(IHomeScheduleFrequencyOwner blackboard, int currentDay, string segmentKey, string behaviourId)
	{
		if (blackboard != null && !string.IsNullOrEmpty(segmentKey) && !string.IsNullOrEmpty(behaviourId))
		{
			blackboard.GetOrCreateFrequencyData().AddRecord(currentDay, segmentKey, behaviourId);
		}
	}

	public static bool ShouldEnableFrequencyLimit(bool isPlaying, bool? mainPlayerNaturalTimeLimited)
    {
        if (!isPlaying) return true;
        if (mainPlayerNaturalTimeLimited.HasValue) return !mainPlayerNaturalTimeLimited.Value;
        return true;
    }

	private static bool IsUnderLimit(HomeActorBehaviourFrequencyData frequencyData, int day, string segmentKey, string behaviourId, HomeBehaviourFrequencyLimit limit)
	{
		if (limit.IsOpposite)
		{
			return frequencyData.GetCountExcept(day, segmentKey, limit.BehaviourId) < limit.Count;
		}
		return frequencyData.GetCount(day, segmentKey, behaviourId) < limit.Count;
	}
}
}
