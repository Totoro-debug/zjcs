using System;
using Zjcs.Official.ChatTips;
using Zjcs.Official.MapCharacterViews;

namespace Zjcs.Official.PlayerBubbles
{
    public interface IPlayerBubbleChatPlayer
    {
        event Action<IChatInfo> OnReceiveChatMsg;
    }
    public interface IPlayerBubbleChatSession
    {
        IPlayerBubbleChatPlayer MainPlayer { get; }
    }
    public interface IPlayerBubbleMapCharacters
    {
        IMyMapController MyMeUiCharacter { get; }
    }
}
