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

public class SimpleContentStrategySystem : SimpleContentStrategy
{
	private SystemMsgDetailDataStrategy mDetailDataStrategy;


	public override string GetContent(ChatInfo msg, Action<long, string> callback = null)
	{
		string str = string.Empty;
		if (msg.Content is ChatContentDataSystem chatContentDataSystem)
		{
			if (Services.Rule(chatContentDataSystem.Data.SystemRuleId) == null)
			{
				return null;
			}
			if (mDetailDataStrategy != null)
			{
				mDetailDataStrategy.ClearCallback();
			}
			mDetailDataStrategy = Services.CreateSystemDetail(chatContentDataSystem.Data);
			mDetailDataStrategy.SetContent(chatContentDataSystem.Data, (string result) =>
			{
				str = result;
				callback?.Invoke(msg.Id, str);
			});
		}
		callback?.Invoke(msg.Id, str);
		return str;
	}

	public override void ClearCallback()
	{
		mDetailDataStrategy?.ClearCallback();
		mDetailDataStrategy = null;
		base.ClearCallback();
	}
}
}
