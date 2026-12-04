// Current original controller; see current-npc-bubble-tips source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.StoryBubbles;
using Zjcs.Official.WorldUI;
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;


namespace Zjcs.Official.EntityBubbleTips
{
public class BubbleTipUI : MonoBehaviour
{
	public IBubbleTipUIService Services { get; set; }
	[SerializeField]
	private CanvasGroup ContentCG;

	[SerializeField]
	private TMP_TypeWriterEffect mWriteEffect;

	[SerializeField]
	private WorldMultiLanguageText mDialogContentText;

	[Tooltip("显示每个字符所需要的时间")]
	[SerializeField]
	private float mShowInterval = 2f;

	[Tooltip("显示每个字符所需要的时间")]
	[SerializeField]
	private float mWordInterval = 0.05f;

	private Queue<BubbleDialogInfo> mTextQueue = new Queue<BubbleDialogInfo>();

	private bool mIsInstant;

	private Coroutine mCoroutine;

	private WaitForSeconds mWaitForSeconds;

	private WaitForSeconds mShowForSeconds;

	private int mCurPlayTimes;

	private int mNeedPlayTimes;

	private int mDialogId;

	private Action mFinishBubbleTipCallback;

	public void Init(int dialogId, float playDeltaTime, int playTimes, bool isInstant, Action finishCb)
	{
		//IL_0010: Unknown result type (might be due to invalid IL or missing references)
		//IL_001a: Expected Obj, but got Unknown
		//IL_0021: Unknown result type (might be due to invalid IL or missing references)
		//IL_002b: Expected Obj, but got Unknown
		mCurPlayTimes = 0;
		mDialogId = dialogId;
		mWaitForSeconds = new WaitForSeconds(playDeltaTime);
		mShowForSeconds = new WaitForSeconds(mShowInterval);
		mNeedPlayTimes = playTimes;
		mIsInstant = isInstant;
		mFinishBubbleTipCallback = finishCb;
		if (((Behaviour)this).isActiveAndEnabled)
		{
			ShowEntry();
		}
	}

	private void OnEnable()
	{
		if (mDialogId != 0)
		{
			ShowEntry();
		}
	}

	private void ShowEntry()
	{
		List<BubbleDialogInfo> dialogInfosById = Services.GetDialogInfosById(mDialogId);
		if (dialogInfosById == null || dialogInfosById.Count == 0)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return;
		}
		ContentCG.alpha = 1f;
		mTextQueue.Clear();
		foreach (BubbleDialogInfo item in dialogInfosById)
		{
			mTextQueue.Enqueue(item);
		}
		DoNext();
	}

	private void DoNext()
	{
		if (IsQueueEmpty())
		{
			DoTalkFinish();
			return;
		}
		SetContent(null);
		BubbleDialogInfo info = mTextQueue.Dequeue();
		PlayDialog(info);
		if (mIsInstant)
		{
			mCoroutine = ((MonoBehaviour)this).StartCoroutine(WaitPlayTalk());
		}
	}

	private IEnumerator WaitPlayTalk()
	{
		yield return mShowForSeconds;
		ContentCG.alpha = 0f;
		yield return mWaitForSeconds;
		ContentCG.alpha = 1f;
		DoNext();
	}

	public void PlayDialog(BubbleDialogInfo info)
	{
		string text = Services.GetText($"bubble_dialog_{info.Id}_{info.Order}");
		SetContent(text);
	}

	public void SetContent(string content)
	{
		if (!string.IsNullOrEmpty(content))
		{
			mDialogContentText.SetKey("{0}", content);
			if (!mIsInstant)
			{
				mWriteEffect.StartType(mWordInterval, OnPlaySingleTalkFinish);
			}
		}
	}

	private bool IsQueueEmpty()
	{
		return mTextQueue.Count == 0;
	}

	private void OnPlaySingleTalkFinish(bool isBreakOff)
	{
		if (((Component)this).gameObject.activeInHierarchy && ((Behaviour)this).isActiveAndEnabled)
		{
			mCoroutine = ((MonoBehaviour)this).StartCoroutine(WaitPlayTalk());
		}
	}

	private void DoTalkFinish()
	{
		mTextQueue.Clear();
		if (mCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mCoroutine);
		}
		if (mNeedPlayTimes < 0)
		{
			ShowEntry();
		}
		else if (mNeedPlayTimes > mCurPlayTimes)
		{
			StopBubble();
			mFinishBubbleTipCallback?.Invoke();
		}
		else
		{
			mCurPlayTimes++;
			ShowEntry();
		}
	}

	public void StopBubble()
	{
		mTextQueue.Clear();
		if (mCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mCoroutine);
			mCoroutine = null;
		}
		mDialogId = 0;
		mWaitForSeconds = null;
		mShowForSeconds = null;
		mCurPlayTimes = 0;
		mNeedPlayTimes = 0;
		mFinishBubbleTipCallback = null;
		ContentCG.alpha = 0f;
	}
}

}
