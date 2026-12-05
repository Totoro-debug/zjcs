// Complete current original class; see player-bubble-handlers receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using IEventReceiver=Zjcs.Official.World.Map13EntityEvents.IEventReceiver;
using SceneType=Zjcs.Official.HomeCamera.SceneType;
using SceneData=Zjcs.Official.PlayerBubbles.IPlayerBubbleSceneData;
using CharacterLiteStatusInfo=Zjcs.Official.PlayerBubbles.IPlayerBubbleLiteStatusInfo;
using PlayerBehaviourStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourData;
using PlayerChatStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleChatStatusData;
using PlayerBehaviourStatusInfo=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourRule;
using System.ComponentModel;


public enum ChatChannelType
{
	[Description("世界频道")]
	World,
	[Description("私聊频道")]
	Private,
	[Description("组队频道")]
	Team,
	[Description("当前频道")]
	Current,
	[Description("公会频道")]
	Legion,
	[Description("挑战赛频道")]
	TeamChallenge,
	[Description("战场频道")]
	Fight,
	[Description("界域频道")]
	Domain,
	[Description("界域挑战赛频道")]
	DomainTeamChallenge,
	[Description("房间频道")]
	Room,
	[Description("躲猫猫频道")]
	HideAndSeek
}
}
