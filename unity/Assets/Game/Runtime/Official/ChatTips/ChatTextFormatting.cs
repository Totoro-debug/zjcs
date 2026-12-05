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
using System.Collections.Generic;
using System.Text.RegularExpressions;
using UnityEngine;
using ChatEmojiInfo=Zjcs.Official.ChatEmoji.IChatEmojiInfo;
using ChatEmojiPackageInfo=Zjcs.Official.ChatEmoji.IChatEmojiPackageInfo;
public static class ChatTextFormatting
{
public static readonly Regex EmojiRegex = new Regex("\\[([0-9]*)\\]", RegexOptions.Singleline);
public static readonly Regex HyperLinkRegex = new Regex("\\[.*?#([0-9]+)\\]", RegexOptions.Singleline);
public static readonly Regex MentionRegex = new Regex("\\[@([^\\]]+)\\]", RegexOptions.Singleline);
public static readonly Regex RichTextSymbolRegex = new Regex("<|>", RegexOptions.Singleline);
public static string TranslateInputStr(string input, Dictionary<int, ChatHyperLinkData> hyperLinkDatas, Dictionary<long, string> mentionedPlayers, IChatContentServices services)
	{
		input = TranslateInputStr(input, services);
		if (hyperLinkDatas != null)
		{
			input = HyperLinkRegex.Replace(input, (Match match) =>
			{
				if (!int.TryParse(match.Groups[1].Value, out var result))
				{
					return match.Groups[0].Value;
				}
				if (!hyperLinkDatas.TryGetValue(result, out var value))
				{
					return match.Groups[0].Value;
				}

				return services.HyperLinkText(value, result, true);
			});
		}
		if (mentionedPlayers != null && mentionedPlayers.Count > 0)
		{
			HashSet<string> mentionedSet = new HashSet<string>(mentionedPlayers.Values);
			input = MentionRegex.Replace(input, (Match match) =>
			{
				string value = match.Groups[1].Value;
				return (!mentionedSet.Contains(value)) ? match.Groups[0].Value : ("<color=#" + ColorUtility.ToHtmlStringRGB(services.ChatMentionColor) + ">@" + value + "</color>");
			});
		}
		return input;
	}
public static string TranslateInputStr(string input, IChatContentServices services)
	{
		input = RichTextSymbolRegex.Replace(input, (Match match) => "*");
		input = EmojiRegex.Replace(input, (Match match) =>
		{
			if (!int.TryParse(match.Groups[1].Value, out var result))
			{
				return match.Groups[0].Value;
			}
			ChatEmojiInfo chatEmojiInfo = services.Emoji.Emoji(result);
			if (chatEmojiInfo == null)
			{
				return match.Groups[0].Value;
			}
			ChatEmojiPackageInfo chatEmojiPackageInfo = services.Emoji.Package(chatEmojiInfo.PackageId);
			return (chatEmojiPackageInfo == null || string.IsNullOrEmpty(chatEmojiPackageInfo.AssetName)) ? match.Groups[0].Value : ChatEmojiText.GetEmojiStr(services.Emoji, chatEmojiInfo);
		});
		return input;
	}
public static string GetEmojiNameKey(int emojiId)
	{
		return $"emoji_name_{emojiId}";
	}
}
}
