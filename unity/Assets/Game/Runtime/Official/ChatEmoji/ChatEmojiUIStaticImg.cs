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

public class ChatEmojiUIStaticImg : ChatEmojiUIBase
{
	[SerializeField]
	private ImageProxy mEmojiImg;

	[SerializeField]
	private ImageProxy mEmojiMask;

	[SerializeField]
	private GameObject mEmojiMaskGo;

	[SerializeField]
	private MultiLanguageText mEmojiTxt;

	[SerializeField]
	private MultiLanguageText mEmojiTxtMask;

	protected override void Refresh()
	{
		mEmojiImg.Load(SubResPath);
		mEmojiMaskGo.SetActive(mLocked);
		if (mLocked)
		{
			mEmojiMask.Load(SubResPath);
		}
		if ((Object)(object)mEmojiTxt != (Object)null)
		{
			CultureTextArg cultureTextArg = new CultureTextArg(ChatEmojiText.GetEmojiTxtKey(mInfo.Id));
			mEmojiTxt.Format(cultureTextArg);
			if ((Object)(object)mEmojiTxtMask != (Object)null)
			{
				mEmojiTxtMask.Format(cultureTextArg);
				((Component)mEmojiTxt).gameObject.SetActive(!mLocked);
				((Component)mEmojiTxtMask).gameObject.SetActive(mLocked);
			}
			else
			{
				mEmojiTxt.Color = (mLocked ? Services.EmojiMaskColor : Color.white);
			}
		}
	}

	protected override void Clear()
	{
		mEmojiImg.Clear();
		mEmojiMask.Clear();
		base.Clear();
	}
}
}
