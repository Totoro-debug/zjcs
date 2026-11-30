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
public readonly struct HomeTimedBehaviourSelectionContext
{
    public IHomeData HomeData { get; }
    public IHomeSchedulePointSelection Snapshot { get; }
    public HomeActorBehaviourFrequencyData FrequencyData { get; }
    public int CurrentDay { get; }
    public bool EnableFrequencyLimit { get; }
    public object Blackboard { get; }
    public Func<int, int, int> Range { get; }
    public HomeTimedBehaviourSelectionContext(IHomeData homeData, IHomeSchedulePointSelection snapshot,
        HomeActorBehaviourFrequencyData frequencyData, int currentDay, bool enableFrequencyLimit,
        Func<int, int, int> range, object blackboard = null)
    {
        HomeData = homeData; Snapshot = snapshot; FrequencyData = frequencyData; CurrentDay = currentDay;
        EnableFrequencyLimit = enableFrequencyLimit; Range = range; Blackboard = blackboard;
    }
}
}
