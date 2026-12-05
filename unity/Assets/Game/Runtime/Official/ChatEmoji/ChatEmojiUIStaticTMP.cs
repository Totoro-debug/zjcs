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
using TMPro;
using UnityEngine;

public class ChatEmojiUIStaticTMP : ChatEmojiUIBase
{
	[SerializeField]
	private TextMeshProUGUI mEmojiImg;

	[SerializeField]
	private TextMeshProUGUI mEmojiMask;

	protected override void Refresh()
	{
		((TMP_Text)mEmojiImg).text = ChatEmojiText.GetEmojiStr(Services, mInfo);
		((Component)mEmojiMask).gameObject.SetActive(mLocked);
		if (mLocked)
		{
			((TMP_Text)mEmojiMask).text = ChatEmojiText.GetEmojiStr(Services, mInfo, Services.EmojiMaskColor);
		}
	}
}
}
