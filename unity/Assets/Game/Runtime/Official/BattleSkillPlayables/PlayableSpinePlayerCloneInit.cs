using UnityEngine;
using Zjcs.Official.CombatAppearance;

// Original current source player-clone initialization and release order.
public class PlayableSpinePlayerCloneInit : PlayableSpineCloneInit
{
    public AppearanceCharacter AppearanceCharacter;

    public override void Init(Component skeletonRenderer)
    {
        if (skeletonRenderer.TryGetComponent<PlayerAppearance>(out var playerAppearance))
            AppearanceCharacter.SetRuntimeData(playerAppearance.AppearanceRuntimeData);
    }

    public override void Clear() => AppearanceCharacter.Release();
}
