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
public sealed class HomeActionBehaviourDefinition
{
	public string BehaviourId;

	public HomeActionBehaviourType BehaviourType;

	public EFurniture RequiredFurniture;

	public Vector2Int DefaultDurationRange;

	public AssetGuidProxy<ScriptableObject> DirectActionGraphProxy;

	public int GetRandomDuration(Func<int, int, int> range)
	{
		if (DefaultDurationRange.x == DefaultDurationRange.y)
		{
			return DefaultDurationRange.x;
		}
		return HomeScheduleRandom.Range(DefaultDurationRange.x, DefaultDurationRange.y, range);
	}

	public bool TryGetDirectActionGraphProxy(out AssetGuidProxy<ScriptableObject> actionGraphProxy)
	{
		actionGraphProxy = DirectActionGraphProxy;
		if (actionGraphProxy != null)
		{
			return !string.IsNullOrEmpty(actionGraphProxy.AssetGuid);
		}
		return false;
	}
}
}
