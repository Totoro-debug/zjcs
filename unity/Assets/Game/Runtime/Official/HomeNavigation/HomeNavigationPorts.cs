// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public interface IHomeNavigatorActorState
{
    long ActorId { get; }
    HomeCharacterType ActorType { get; }
    string CurrentSpaceId { get; }
    string CurrentUnitId { get; }
    string CurrentPointId { get; }
    string CurrentRouteNodeId { get; }
    bool HasCurrentTemporaryRouteEdgePosition { get; }
    HomeTemporaryRouteEdgePosition CurrentTemporaryRouteEdgePosition { get; }
}

public sealed class HomeSchedulePointSelection : Zjcs.Official.HomeActorSchedule.IHomeSchedulePointSelection
{
    public HomeRuntimeBindingSnapshot Snapshot { get; }
    public HomeSchedulePointSelection(HomeRuntimeBindingSnapshot snapshot)
    {
        Snapshot = snapshot ?? throw new ArgumentNullException(nameof(snapshot));
    }
    public bool SelectUnitPoint(string behaviourId) => Snapshot.SelectUnitPoint(behaviourId).IsSuccess;
    public bool SelectReachableUnitPoint(string behaviourId, object actorBlackboard)
    {
        if (!(actorBlackboard is IHomeNavigatorActorState actor))
            throw new ArgumentException("Bind the original actor navigation state", nameof(actorBlackboard));
        return Snapshot.SelectReachableUnitPoint(behaviourId, actor).IsSuccess;
    }
}
}
