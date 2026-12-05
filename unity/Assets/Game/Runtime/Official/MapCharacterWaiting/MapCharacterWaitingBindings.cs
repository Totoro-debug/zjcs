using System;
using UnityEngine;
namespace Zjcs.Official.MapCharacterWaiting
{
    // Only the read/event surface consumed by the original presentation view.
    public interface IMapCharacterActionWaitingState
    {
        event Action OnWaitingStartStateUpdated;
        bool ShouldShowLeaderWaitingIcon(long leaderPlayerId);
        bool TryGetLeaderWaitingActionId(long leaderPlayerId,out int playerActionId);
    }
    public interface IMapCharacterWaitingAction { string SubResourcePath { get; } }
    public interface IMapCharacterWaitingActions
    { bool TryGetByMapCharActionId(int playerActionId,out IMapCharacterWaitingAction info); }
    public interface IMapCharacterWaitingScene
    { GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays); }
    public static class MapCharacterWaitingInstantiation
    {
        // UIUtils.Instantiate(..., AutoActive) preserves all native local transforms.
        public static GameObject Instantiate(IMapCharacterWaitingScene scene,GameObject prefab,Transform parent)
        { var value=scene.Instantiate(prefab,parent,false);value.SetActive(true);return value; }
    }
}
