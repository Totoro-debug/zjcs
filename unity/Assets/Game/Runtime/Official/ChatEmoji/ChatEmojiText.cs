// Complete current original class; see current-chat-emoji receipt.
namespace Zjcs.Official.ChatEmoji
{
using Object=UnityEngine.Object;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using ImageProxy=Zjcs.Official.ProfessionUI.ImageProxy;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureTextArg=Zjcs.Official.World.NativeLabelUI.Framework.CultureTextArg;
using ChatEmojiInfo=Zjcs.Official.ChatEmoji.IChatEmojiInfo;
using ChatEmojiPackageInfo=Zjcs.Official.ChatEmoji.IChatEmojiPackageInfo;
using DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using Disposable=Zjcs.Official.WorldUI.WorldStatusDisposable;
using Zjcs.Official.ProfessionUI;
using UnityEngine;
public static class ChatEmojiText
{
public static string GetEmojiStr(IChatEmojiServices services, ChatEmojiInfo info, Color? color = null)
	{
		if (info == null)
		{
			return string.Empty;
		}
		ChatEmojiPackageInfo chatEmojiPackageInfo = services.Package(info.PackageId);
		_ = string.Empty;
		string arg = string.Empty;
		if (color.HasValue)
		{
			arg = " color=#" + ColorUtility.ToHtmlStringRGBA(color.Value);
		}
		return $"<sprite=\"{chatEmojiPackageInfo.AssetName}\" index={info.Index}{arg}>";
	}
public static string GetEmojiTxtKey(int emojiId)
	{
		return $"emoji_txt_{emojiId}";
	}
}
}
