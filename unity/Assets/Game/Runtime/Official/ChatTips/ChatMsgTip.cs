// Complete current original class; see current-chat-tips receipt.
namespace Zjcs.Official.ChatTips
{
using Object=UnityEngine.Object;
using IWindowOperator=Zjcs.Official.ProfessionUI.IWindowOperator;
using UITouchPass=Zjcs.Official.PartnersUI.UITouchPass;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataDialog=Zjcs.Official.ChatTips.IChatContentDataDialog;
using ChatContentDataEmoji=Zjcs.Official.ChatTips.IChatContentDataEmoji;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatContentDataSendRedPacket=Zjcs.Official.ChatTips.IChatContentDataSendRedPacket;
using ChatHyperLinkData=Zjcs.Official.ChatTips.IChatHyperLinkData;
using SystemMsgDetailDataStrategy=Zjcs.Official.ChatTips.IChatSystemDetailStrategy;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using AutoAlignForSingleMultiLineText=Zjcs.Official.WorldUI.WorldAutoAlignForSingleMultiLineText;
using Zjcs.Official.UiTips;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.WorldToUI;
using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class ChatMsgTip : ITips, IChatMsgProvider
{
	public AutoAlignForSingleMultiLineText MsgContent;

	public TextMeshProUGUI MsgContentTmp;

	public ChatInfo ChatMsg;

	public GameObject NormalMsgBg;

	public GameObject SystemMsgBg;

	public float DurationS = 4f;

	public WorldToUIFollowerAttachment FollowerAttachment;

	[SerializeField]
	private ChatEmojiItem mEmoji;

	private SimpleContentStrategy mSimpleContentStrategy;



    private IChatContentServices Services { get; set; }
    private IWorldToUIManager WorldToUIManager { get; set; }
    public void Configure(IChatContentServices services,IWorldToUIManager followers)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind original chat tip before Awake.");
        Services=services??throw new ArgumentNullException(nameof(services));
        WorldToUIManager=followers??throw new ArgumentNullException(nameof(followers));
    }

	public void Show(ChatInfo msg)
	{
		base.Show(DurationS);
		ChatMsg = msg;
		bool flag = ChatMsg.MsgType == ChatMsgType.Normal;
		if ((Object)(object)NormalMsgBg != (Object)null)
		{
			NormalMsgBg.SetActive(flag);
		}
		if ((Object)(object)SystemMsgBg != (Object)null)
		{
			SystemMsgBg.SetActive(!flag);
		}
		bool flag2 = msg.ContentType == ChatContentType.Emoji;
		((Component)MsgContent).gameObject.SetActive(!flag2);
		((Component)mEmoji).gameObject.SetActive(flag2);
		((Graphic)MsgContentTmp).raycastTarget = ChatMsg.HyperLinkInfos != null && ChatMsg.HyperLinkInfos.Count > 0;
		if (flag)
		{
			if (flag2)
			{
				if (msg.Content is ChatContentDataEmoji chatContentDataEmoji)
				{
					mEmoji.Init(chatContentDataEmoji.EmojiId);
				}
				return;
			}
			if (mSimpleContentStrategy != null)
			{
				mSimpleContentStrategy.ClearCallback();
			}
			mSimpleContentStrategy = ChatSimpleContentFactory.GetSimpleContentStrategy(ChatMsg, Services);
			string content = mSimpleContentStrategy.GetContent(ChatMsg);
			MsgContent.SetText(content);
		}
		else
		{
			ChatContentDataSystem chatContentDataSystem = msg.Content as ChatContentDataSystem;
			ChatSystemMsgRuleInfo chatSystemMsgRuleInfo = Services.Rule(chatContentDataSystem.Data.SystemRuleId);
			if (chatSystemMsgRuleInfo != null && chatSystemMsgRuleInfo.RuleType == ChatSystemMsgRuleType.ChangeSkill)
			{
				MsgContent.SetKey("ui_chat_player_change_skill");
			}
		}
	}

	protected override void OnDisable()
	{
		mSimpleContentStrategy?.ClearCallback();
		mSimpleContentStrategy = null;
		base.OnDisable();
	}

	public ChatInfo GetChatMsg()
	{
		return ChatMsg;
	}

	public void SetAttach(Transform target)
	{
		WorldToUIManager.GetLastUpdater().AddAttachment(target, FollowerAttachment);
	}

	public void DeAttach()
	{
		if (WorldToUIManager != null)
		{
			WorldToUIManager.Recycle(FollowerAttachment);
		}
	}
}
}
