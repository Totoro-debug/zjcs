using Zjcs.Official.World.Map13EntityFadeHandlers;

namespace Zjcs.Official.CharacterAppearPlayables
{
    public interface ICharacterAppearState
    {
        long PlayerId { get; }
        bool IsWorldCharacter { get; }
        bool IsAppearPlayableBlocked();
    }
    public interface ICharacterAppearScene
    {
        long MainPlayerId { get; }
        Map13LoadingPanelState LoadingPanel { get; }
    }
}
