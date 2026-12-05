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

public abstract class ChatEmojiUIBase : UIBase
{
	protected ChatEmojiInfo mInfo;

	protected bool mLocked;

	protected DisposableBag mAssetDisposable;




	protected string SubResPath => mInfo.GetSubResPath(Services.CurrentLanguage);

    protected IChatEmojiServices Services { get; private set; }
    public void Configure(IChatEmojiServices services)
    {
        if(_Inited)throw new System.InvalidOperationException("Bind original emoji services before initialization.");
        Services=services??throw new System.ArgumentNullException(nameof(services));
    }

	public void Init(ChatEmojiInfo info, bool lockState)
	{
		InitWrapper(() =>
		{
			mInfo = info;
			mLocked = lockState;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mAssetDisposable = default;
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		Clear();
		base.OnDisableAndInited();
	}

	protected abstract void Refresh();

	protected virtual void Clear()
	{
		mAssetDisposable.Dispose();
	}
}
}
