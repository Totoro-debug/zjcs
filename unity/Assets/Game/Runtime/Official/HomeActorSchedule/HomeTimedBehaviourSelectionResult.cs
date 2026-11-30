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
public readonly struct HomeTimedBehaviourSelectionResult
{
	public readonly string SegmentId;

	public readonly string FrequencySegmentKey;

	public readonly HomeActionBehaviourDefinition Definition;

	private HomeTimedBehaviourSelectionResult(string segmentId, string frequencySegmentKey, HomeActionBehaviourDefinition definition)
	{
		SegmentId = segmentId;
		FrequencySegmentKey = frequencySegmentKey;
		Definition = definition;
	}

	internal static HomeTimedBehaviourSelectionResult Create(HomeTimedBehaviourSegment segment, string frequencySegmentKey, HomeActionBehaviourDefinition definition)
	{
		return new HomeTimedBehaviourSelectionResult(segment.SegmentId, frequencySegmentKey, definition);
	}
}
}
