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
public sealed class HomeActorBehaviourFrequencyData
{
	private int mDay = -1;

	public Dictionary<string, Dictionary<string, int>> RecordDict { get; } = new Dictionary<string, Dictionary<string, int>>();

	public void TryClear(int day)
	{
		if (mDay != day)
		{
			mDay = day;
			RecordDict.Clear();
		}
	}

	public void AddRecord(int day, string segmentKey, string behaviourId)
	{
		if (!string.IsNullOrEmpty(segmentKey) && !string.IsNullOrEmpty(behaviourId))
		{
			TryClear(day);
			if (!RecordDict.TryGetValue(segmentKey, out var value))
			{
				value = new Dictionary<string, int>();
				RecordDict.Add(segmentKey, value);
			}
			value.TryGetValue(behaviourId, out var value2);
			value[behaviourId] = value2 + 1;
		}
	}

	public int GetCount(int day, string segmentKey, string behaviourId)
	{
		if (string.IsNullOrEmpty(segmentKey) || string.IsNullOrEmpty(behaviourId))
		{
			return 0;
		}
		TryClear(day);
		if (!RecordDict.TryGetValue(segmentKey, out var value))
		{
			return 0;
		}
		return CollectionExtensions.GetValueOrDefault<string, int>((IReadOnlyDictionary<string, int>)value, behaviourId, 0);
	}

	public int GetCountExcept(int day, string segmentKey, string excludedBehaviourId)
	{
		if (string.IsNullOrEmpty(segmentKey))
		{
			return 0;
		}
		TryClear(day);
		if (!RecordDict.TryGetValue(segmentKey, out var value))
		{
			return 0;
		}
		int num = 0;
		string text = default;
		int num2 = default;
		foreach (KeyValuePair<string, int> item in value)
		{
			item.Deconstruct(out text, out num2);
			string a = text;
			int num3 = num2;
			if (!string.Equals(a, excludedBehaviourId, StringComparison.Ordinal))
			{
				num += num3;
			}
		}
		return num;
	}
}
}
