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
public interface IHomeScheduleFurnitureAvailability
{
    bool HasFurniture(EFurniture type);
}
public interface IHomeData
{
    IHomeScheduleFurnitureAvailability PlayerData { get; }
}
public interface IHomeSchedulePointSelection
{
    // Run the complete original query (including its selection side effects).
    bool SelectUnitPoint(string behaviourId);
    bool SelectReachableUnitPoint(string behaviourId, object actorBlackboard);
}
public interface IHomeScheduleFrequencyOwner
{
    HomeActorBehaviourFrequencyData GetOrCreateFrequencyData();
}
public static class HomeScheduleRandom
{
    // Common.RandomUtils.Range's validation/fallback with an explicit source.
    public static int Range(int start, int end, Func<int, int, int> range)
    {
        if (end <= start) throw new ArgumentOutOfRangeException($"RandomUtils Range Error, start:{start} end:{end}, End must bigger than Star");
        if (range == null) throw new InvalidOperationException("Bind the original actor random source");
        int value = range(start, end);
        if (value < start || value >= end) {
            Debug.LogError("Original Home actor random source returned an out-of-range value");
            value = start;
        }
        return value;
    }
    public static float Range(float start, float end, Func<int, int, int> range)
    {
        float num = end - start;
        if (num < 1E-05f) return start;
        return start + num * ((float)Range(0, 1000000, range) / 1000000f);
    }
}
}
