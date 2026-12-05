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
public static class ChatSimpleContentFactory
{
static T Create<T>(IChatContentServices services) where T:SimpleContentStrategy,new(){var result=new T();result.Configure(services);return result;}
public static SimpleContentStrategy GetSimpleContentStrategy(ChatInfo msg, IChatContentServices services)
	{
		SimpleContentStrategy result = null;
		switch (msg.ContentType)
		{
		case ChatContentType.Dialog:
			result = Create<SimpleContentStrategyDialog>(services);
			break;
		case ChatContentType.Emoji:
			result = Create<SimpleContentStrategyEmoji>(services);
			break;
		case ChatContentType.System:
			result = Create<SimpleContentStrategySystem>(services);
			break;
		case ChatContentType.SendRedPacket:
			result = Create<SimpleContentStrategySendRedPacket>(services);
			break;
		default:
		{
			UnityEngine.Debug.LogError("GetSimpleContentStrategy no support type:"+msg.ContentType);
			break;
		}
		}
		return result;
	}
}
}
