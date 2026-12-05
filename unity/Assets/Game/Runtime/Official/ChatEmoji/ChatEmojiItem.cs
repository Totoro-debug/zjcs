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

public class ChatEmojiItem : UIBase
{
	[SerializeField]
	private RectTransform mSlot;

	private ChatEmojiUIBase mEmojiUI;

	private bool mLocked;

	private ChatEmojiInfo mInfo;

	private DisposableBag mAssetDisposable;



    protected IChatEmojiServices Services { get; private set; }
    public void Configure(IChatEmojiServices services)
    {
        if(_Inited)throw new System.InvalidOperationException("Bind original emoji services before initialization.");
        Services=services??throw new System.ArgumentNullException(nameof(services));
    }

	public void Init(ChatEmojiInfo info, bool lockState = false)
	{
		InitWrapper(() =>
		{
			mInfo = info;
			mLocked = lockState;
		});
	}

	public void Init(int emojiId, bool lockState = false)
	{
		InitWrapper(() =>
		{
			mInfo = Services.Emoji(emojiId);
			mLocked = lockState;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mAssetDisposable = default;
		mEmojiUI = GetEmojiUI(mInfo);
		mEmojiUI.Init(mInfo, mLocked);
	}

	protected override void OnDisableAndInited()
	{
		if ((Object)(object)mEmojiUI != (Object)null)
		{
			Object.Destroy((Object)(object)((Component)mEmojiUI).gameObject);
			mEmojiUI = null;
		}
		mAssetDisposable.Dispose();
		base.OnDisableAndInited();
	}

	private ChatEmojiUIBase GetEmojiUI(ChatEmojiInfo info)
	{
		return Services.Instantiate<ChatEmojiUIBase>(Disposable.AddTo<IProfessionAssetOperation<GameObject>>(Services.LoadPrefab(info.ResourcePath), ref mAssetDisposable).Result, (Transform)(object)mSlot);
	}
}
}
