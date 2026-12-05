// Complete current original class; see player-bubble-chat-handlers receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ChatTips;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using GridTransformComponent=Zjcs.Official.EntityTransformViews.ECGridTransformData;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;
using System;
using System.Collections.Generic;
using UnityEngine;

public abstract class PlayerBubbleHandlerChat : PlayerBubbleHandler
{
	public List<ChatChannelType> ChannelTypeList;

	public int CheckDis = 5;

	private PlayerBubbleChat mBubble;

	private const PlayerBubblePriority kPriority = PlayerBubblePriority.Medium;

    private IPlayerBubbleChatSession ChatSession { get; set; }
    private IChatContentServices ChatContent { get; set; }
    public void ConfigureChat(IPlayerBubbleChatSession session,IChatContentServices content)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original chat handler.");
        ChatSession=session??throw new ArgumentNullException(nameof(session));
        ChatContent=content??throw new ArgumentNullException(nameof(content));
    }

	public override void MyEntity_OnStart(MyEntity myEntity, bool newEntity)
	{
		base.MyEntity_OnStart(myEntity, newEntity);
		ChatSession.MainPlayer.OnReceiveChatMsg += new Action<ChatInfo>(MainPlayer_OnReceiveChatMsg);
	}

	public override void MyEntity_OnRemove(MyEntity entity)
	{
		base.MyEntity_OnRemove(entity);
		if (ChatSession.MainPlayer != null)
		{
			ChatSession.MainPlayer.OnReceiveChatMsg -= new Action<ChatInfo>(MainPlayer_OnReceiveChatMsg);
		}
	}

	private void MainPlayer_OnReceiveChatMsg(ChatInfo msg)
	{
		if (!Active || mPlayerId != msg.Sender || !ChannelTypeList.Contains((ChatChannelType)msg.ChannelType) || ((Object)(object)mMyCharacter != (Object)null && RobotState.IsRobot))
		{
			return;
		}
		GridTransformComponent mainPlayerGrid = GetMainPlayerGrid();
		if (mainPlayerGrid == null)
		{
			return;
		}
		GridTransformComponent component = mEntityComp.Entity.GetComponent<GridTransformComponent>();
		if (component == null || Pos2d.Distance(mainPlayerGrid.Pos, component.Pos) > CheckDis)
		{
			return;
		}
		if (msg.MsgType == ChatMsgType.System)
		{
			ChatContentDataSystem chatContentDataSystem = msg.Content as ChatContentDataSystem;
			ChatSystemMsgRuleInfo chatSystemMsgRuleInfo = ChatContent.Rule(chatContentDataSystem.Data.SystemRuleId);
			if (chatSystemMsgRuleInfo == null || chatSystemMsgRuleInfo.RuleType != ChatSystemMsgRuleType.ChangeSkill)
			{
				return;
			}
		}
		if (BubbleController.CanPlayBubble(PlayerBubblePriority.Medium, isTrigger: true))
		{
			if ((Object)(object)mBubble != (Object)null)
			{
				BubbleController.StopBubble(mBubble, instant: true);
			}
			mBubble = GetBubble<PlayerBubbleChat>(PlayerBubbleType.Chat, PlayerBubblePriority.Medium, trigger: true);
			mBubble.SetChatMsg(msg).SetCloseCallback(OnEffectComlete);
			BubbleController.PlayBubble(mBubble);
		}
	}

	protected override void OnActiveChanged()
	{
		if (!Active && !((Object)(object)mBubble == (Object)null))
		{
			BubbleController.StopBubble(mBubble, instant: true);
		}
	}

	protected override void OnBubbleStop(PlayerBubbleBase bubble)
	{
		base.OnBubbleStop(bubble);
		mBubble = null;
	}

	protected abstract GridTransformComponent GetMainPlayerGrid();

	private void OnEffectComlete()
	{
		BubbleController.StopBubble(mBubble, instant: true);
	}
}
}
