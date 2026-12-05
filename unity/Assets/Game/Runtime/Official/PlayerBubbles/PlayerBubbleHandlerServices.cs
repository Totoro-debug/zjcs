using System;
using System.Collections.Generic;
using Zjcs.Official.HomeCamera;

namespace Zjcs.Official.PlayerBubbles
{
    public interface IPlayerBubbleSceneData { SceneType SceneType { get; } }
    public interface IPlayerBubbleSceneManager
    {
        IPlayerBubbleSceneData ActiveScene { get; }
        event Action<IPlayerBubbleSceneData> OnPreLoadScene;
        event Action<IPlayerBubbleSceneData,IPlayerBubbleSceneData> OnActiveScenePostUpdate;
    }
    public interface IPlayerBubbleRobotState
    {
        bool IsRobot { get; }
        event Action<bool> OnPlayerRobotStateUpdate;
    }
    public interface IPlayerBubblePlayerContext
    {
        long Id { get; }
        bool ContainChannel(ChatChannelType type,long channelId);
    }
    public interface IPlayerBubbleHandlerSession
    {
        bool HasMeManager { get; }
        bool IsGamePlayback { get; }
        IPlayerBubblePlayerContext MainPlayer { get; }
    }
    public interface IPlayerBubbleChatStatusData : IPlayerBubbleBehaviourData
    {
        ChatChannelType ChannelType { get; }
        long ChannelId { get; }
        bool IsSameChannel(ChatChannelType type,long channelId);
    }
    public interface IPlayerBubbleLiteStatusInfo
    {
        Dictionary<PlayerBehaviourStatus,IPlayerBubbleBehaviourData> BehaviourStatusDict { get; }
    }
    public interface IPlayerBubbleLiteStatusInfoManager
    {
        IDisposable Subscribe(long playerId,Action<IPlayerBubbleLiteStatusInfo> callback,bool immediatelyCall=true);
    }
    public interface IPlayerBubbleBehaviourRule { bool Trigger { get; } }
    public interface IPlayerBubbleChatChannelRule { bool ShowBubble { get; } }
    public interface IPlayerBubbleStatusRules
    {
        IPlayerBubbleBehaviourRule Behaviour(PlayerBehaviourStatus status);
        IPlayerBubbleChatChannelRule ChatChannel(ChatChannelType type);
    }
}
