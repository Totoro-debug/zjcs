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
[CreateAssetMenu(menuName = "Home/Behaviour/Action Behaviour Catalog")]
public sealed class HomeActionBehaviourCatalog : ScriptableObject
{
	public List<HomeActionBehaviourDefinition> Definitions = new List<HomeActionBehaviourDefinition>();

	public List<HomeTimedBehaviourSegment> TimedSegments = new List<HomeTimedBehaviourSegment>();

	private Dictionary<string, HomeActionBehaviourDefinition> mDefinitionMap;

	public Dictionary<string, HomeActionBehaviourDefinition> DefinitionMap => mDefinitionMap ?? (mDefinitionMap = BuildDefinitionMap());

	public bool TryGetDefinition(string behaviourId, out HomeActionBehaviourDefinition definition)
	{
		definition = null;
		if (string.IsNullOrEmpty(behaviourId))
		{
			return false;
		}
		return DefinitionMap.TryGetValue(behaviourId, out definition);
	}

	private Dictionary<string, HomeActionBehaviourDefinition> BuildDefinitionMap()
	{
		Dictionary<string, HomeActionBehaviourDefinition> dictionary = new Dictionary<string, HomeActionBehaviourDefinition>(StringComparer.Ordinal);
		if (Definitions != null)
		{
			foreach (HomeActionBehaviourDefinition definition in Definitions)
			{
				if (!string.IsNullOrEmpty(definition.BehaviourId))
				{
					dictionary.TryAdd(definition.BehaviourId, definition);
				}
			}
		}
		return dictionary;
	}
}
}
