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
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;

public class ChatEmojiUIDynamic : ChatEmojiUIBase
{
	[SerializeField]
	private SkeletonGraphic mEmoji;

	protected override void Refresh()
	{
		mEmoji.skeletonDataAsset = Disposable.AddTo<IProfessionAssetOperation<SkeletonDataAsset>>(Services.Resources.LoadAsset<SkeletonDataAsset>(SubResPath), ref mAssetDisposable).Result;
		mEmoji.Initialize(true);
		mEmoji.timeScale = ((!mLocked) ? 1 : 0);
		((Graphic)mEmoji).color = (mLocked ? Services.EmojiMaskColor : Color.white);
	}
}
}
