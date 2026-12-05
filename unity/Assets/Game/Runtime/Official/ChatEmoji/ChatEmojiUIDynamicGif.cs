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
using UnityEngine.UI;

public class ChatEmojiUIDynamicGif : ChatEmojiUIBase
{
	[SerializeField]
	private Animator mAnimator;

	[SerializeField]
	private Image mEmojiImg;

	private string kDefaultClipName = "Default";

	private string kDefaultStateName = "Show";

	private RuntimeAnimatorController mRuntimeAnimatorController;

	protected override void Refresh()
	{
		AnimationClip result = Disposable.AddTo<IProfessionAssetOperation<AnimationClip>>(Services.Resources.LoadAsset<AnimationClip>(SubResPath), ref mAssetDisposable).Result;
		if (mRuntimeAnimatorController == null)
		{
			mRuntimeAnimatorController = (RuntimeAnimatorController)new AnimatorOverrideController(mAnimator.runtimeAnimatorController);
		}
		RuntimeAnimatorController val = mRuntimeAnimatorController;
		((AnimatorOverrideController)((val is AnimatorOverrideController) ? val : null))[kDefaultClipName] = result;
		mAnimator.runtimeAnimatorController = mRuntimeAnimatorController;
		if (mLocked)
		{
			mAnimator.Play(kDefaultStateName, 0, 0f);
		}
		else
		{
			mAnimator.Play(kDefaultStateName);
		}
		mAnimator.speed = ((!mLocked) ? 1 : 0);
		((Graphic)mEmojiImg).color = (mLocked ? Services.EmojiMaskColor : Color.white);
	}
}
}
