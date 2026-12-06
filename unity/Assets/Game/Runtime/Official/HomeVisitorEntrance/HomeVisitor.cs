// Selected official native visitor entrance; see its source receipt.
using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Spine.Unity;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.MapTracking;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.HomeVisitorEntrance
{
public class HomeVisitor : ClickableHomeObj
{
    public IHomeVisitorEntranceServices Services { get; set; }
    private IDisposable mNpcRefreshSubscription;
	[SerializeField]
	private CountRedDotBase mCountRedDot;

	[SerializeField]
	private SkeletonAnimation mSkeletonAnimation;

	[SerializeField]
	private string mHasVisitorAnim;

	[SerializeField]
	private string mNoVisitorAnim;

	private int mNotSetNPCCount;

	private CancellationTokenSource mCancellationTokenSource;

	private IHomeVisitorNpcSource HomeNpcManager => Services.NpcSource;

	private void OnEnable()
	{
		Clear();
		mCancellationTokenSource = new CancellationTokenSource();
		UniTaskVoid val = WaitForRefresh(mCancellationTokenSource.Token);
		val.Forget();
	}

	private void OnDisable()
	{
		Clear();
		mNpcRefreshSubscription?.Dispose();
        mNpcRefreshSubscription = null;
	}

	protected override void OnDestroy()
	{
		Clear();
		base.OnDestroy();
	}

	private async UniTaskVoid WaitForRefresh(CancellationToken token)
	{
		await UniTask.WaitUntil(() => HomeNpcManager != null, (PlayerLoopTiming)8, token, false);
		mNpcRefreshSubscription = HomeNpcManager.SubscribeRefresh(Refresh);
		HomeNpcManager.Refresh();
	}

	private void Clear()
	{
		if (mCancellationTokenSource != null)
		{
			mCancellationTokenSource.Cancel();
			mCancellationTokenSource.Dispose();
			mCancellationTokenSource = null;
		}
	}

	protected override void OnValidClick()
	{
		if (mNotSetNPCCount >= 1)
		{
			Services.PopupVisitorTip(HomeNpcManager);
		}
		else
		{
			if (Services.IsHomeVisitFunctionLimited)
			{
				return;
			}
			if (Services.IsHomeVisitServerDisabled)
			{
				Services.ShowError(53892);
				return;
			}
			Services.PopupHomeVisitList();
		}
	}

	public void Refresh()
	{
		mNotSetNPCCount = HomeNpcManager.NotSetNPCCount;
		bool flag = mNotSetNPCCount > 0;
		((Component)mCountRedDot).gameObject.SetActive(flag);
		if (flag)
		{
			mCountRedDot.SetCount(mNotSetNPCCount);
		}
		mSkeletonAnimation.AnimationName = (flag ? mHasVisitorAnim : mNoVisitorAnim);
	}
}
}
