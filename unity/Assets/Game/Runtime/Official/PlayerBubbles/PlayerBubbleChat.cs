// Complete current original bubble; see current-chat-tips receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using Zjcs.Official.ChatTips;
using System;
using UnityEngine;

public class PlayerBubbleChat : PlayerBubbleBase
{
	public ChatMsgTip ChatTips;

	public Vector3 Offset;

	private ChatInfo mChatMsg;

	private ChatMsgTip mMsgTip;

	private Action mTipCloseCallback;

    private IChatTipInstantiation Instantiation { get; set; }
    public void Configure(IChatTipInstantiation instantiation){Instantiation=instantiation??throw new ArgumentNullException(nameof(instantiation));}

	public override void Play()
	{
		base.Play();
		if ((Object)(object)mMsgTip == (Object)null)
		{
			mMsgTip = Instantiation.Instantiate(ChatTips, ((Component)this).transform);
		}
		mMsgTip.SetCloseCallback(mTipCloseCallback);
		mMsgTip.Show(mChatMsg);
		mMsgTip.SetAttach(AttachTarget.transform);
		((Component)mMsgTip.FollowerAttachment).transform.localPosition = Offset;
	}

	public override void Stop(bool instant = false)
	{
		base.Stop(instant);
		if (instant)
		{
			FireOnStop();
		}
		DeActiveSelf();
	}

	public override void Pause()
	{
		FireOnStop();
		DeActiveSelf();
	}

	public PlayerBubbleChat SetChatMsg(ChatInfo msg)
	{
		mChatMsg = msg;
		return this;
	}

	public PlayerBubbleChat SetCloseCallback(Action onClose)
	{
		mTipCloseCallback = onClose;
		return this;
	}

	private void DeActiveSelf()
	{
		if (!((Object)(object)mMsgTip == (Object)null))
		{
			((Component)mMsgTip).transform.SetParent(((Component)this).transform);
			mMsgTip.DeAttach();
			((Component)mMsgTip).gameObject.SetActive(false);
		}
	}
}
}
