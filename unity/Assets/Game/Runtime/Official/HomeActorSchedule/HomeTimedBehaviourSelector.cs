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
public static class HomeTimedBehaviourSelector
{
	public static bool TrySelect(HomeActionBehaviourCatalog catalog, HomeDayTime currentTime, IHomeData homeData, IHomeSchedulePointSelection snapshot, Func<int, int, int> range, out HomeTimedBehaviourSelectionResult result)
	{
		return TrySelect(catalog, currentTime, new HomeTimedBehaviourSelectionContext(homeData, snapshot, null, 0, false, range), out result);
	}

	public static bool TrySelect(HomeActionBehaviourCatalog catalog, HomeDayTime currentTime, HomeTimedBehaviourSelectionContext selectionContext, out HomeTimedBehaviourSelectionResult result)
	{
		result = default;
		(HomeTimedBehaviourSegment, int) tuple = FindMatchedSegment(catalog, currentTime);
		if (tuple.Item1 == null)
		{
			return false;
		}
		string text = HomeBehaviourFrequencyLimiter.BuildSegmentKey(tuple.Item1, tuple.Item2);
		if (!TrySelectExecutableBehaviour(tuple.Item1, text, catalog.DefinitionMap, selectionContext, out var selectedDefinition))
		{
			return false;
		}
		result = HomeTimedBehaviourSelectionResult.Create(tuple.Item1, text, selectedDefinition);
		return true;
	}

	private static (HomeTimedBehaviourSegment Segment, int Index) FindMatchedSegment(HomeActionBehaviourCatalog catalog, HomeDayTime currentTime)
	{
		for (int i = 0; i < catalog.TimedSegments.Count; i++)
		{
			HomeTimedBehaviourSegment homeTimedBehaviourSegment = catalog.TimedSegments[i];
			if (homeTimedBehaviourSegment.Contains(currentTime))
			{
				return (Segment: homeTimedBehaviourSegment, Index: i);
			}
		}
		return default;
	}

	private static bool TrySelectExecutableBehaviour(HomeTimedBehaviourSegment segment, string segmentKey, Dictionary<string, HomeActionBehaviourDefinition> definitionMap, HomeTimedBehaviourSelectionContext selectionContext, out HomeActionBehaviourDefinition selectedDefinition)
	{
		selectedDefinition = null;
		if (segment.HasWeightedCandidates())
		{
			return TrySelectExecutableWeightedBehaviour(segment, segmentKey, definitionMap, selectionContext, out selectedDefinition);
		}
		return false;
	}

	private static bool TrySelectExecutableWeightedBehaviour(HomeTimedBehaviourSegment segment, string segmentKey, Dictionary<string, HomeActionBehaviourDefinition> definitionMap, HomeTimedBehaviourSelectionContext selectionContext, out HomeActionBehaviourDefinition selectedDefinition)
	{
		selectedDefinition = null;
		if (segment.WeightedBehaviours.Count == 0)
		{
			return false;
		}
		List<(HomeActionBehaviourDefinition, int)> list = new List<(HomeActionBehaviourDefinition, int)>();
		int num = 0;
		for (int i = 0; i < segment.WeightedBehaviours.Count; i++)
		{
			HomeWeightedBehaviourReference homeWeightedBehaviourReference = segment.WeightedBehaviours[i];
			if (homeWeightedBehaviourReference.Weight > 0 && TryResolveExecutableDefinition(homeWeightedBehaviourReference.BehaviourId, definitionMap, selectionContext.HomeData, selectionContext, out var definition) && HomeBehaviourFrequencyLimiter.CanSelect(segment, segmentKey, definition.BehaviourId, selectionContext.FrequencyData, selectionContext.CurrentDay, selectionContext.EnableFrequencyLimit))
			{
				list.Add((definition, homeWeightedBehaviourReference.Weight));
				num += homeWeightedBehaviourReference.Weight;
			}
		}
		if (num <= 0)
		{
			return false;
		}
		int num2 = HomeScheduleRandom.Range(0, num, selectionContext.Range);
		for (int j = 0; j < list.Count; j++)
		{
			num2 -= list[j].Item2;
			if (num2 < 0)
			{
				selectedDefinition = list[j].Item1;
				return true;
			}
		}
		return false;
	}

	private static bool TryResolveExecutableDefinition(string behaviourId, Dictionary<string, HomeActionBehaviourDefinition> definitionMap, IHomeData homeData, HomeTimedBehaviourSelectionContext selectionContext, out HomeActionBehaviourDefinition definition)
	{
		if (!definitionMap.TryGetValue(behaviourId, out definition))
		{
			return false;
		}
		if (!CanExecuteByFurniture(definition.RequiredFurniture, homeData))
		{
			return false;
		}
		return CanExecuteByAvailablePoint(behaviourId, selectionContext);
	}

	private static bool CanExecuteByFurniture(EFurniture requiredFurniture, IHomeData homeData)
	{
		if (requiredFurniture == EFurniture.None)
		{
			return true;
		}
		return homeData?.PlayerData.HasFurniture(requiredFurniture) ?? false;
	}

	private static bool CanExecuteByAvailablePoint(string behaviourId, HomeTimedBehaviourSelectionContext selectionContext)
	{
		if (selectionContext.Blackboard == null)
		{
			return selectionContext.Snapshot.SelectUnitPoint(behaviourId);
		}
		return selectionContext.Snapshot.SelectReachableUnitPoint(behaviourId, selectionContext.Blackboard);
	}
}
}
