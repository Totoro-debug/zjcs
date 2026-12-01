namespace Zjcs.Official.HomeTaskActivityUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;

public class ActivityPiggyBankStarEffectTaskDriver : MonoBehaviour
{
	public IHomeTaskActivityServices Services { get; set; }

	private bool TryGetPiggyBank(out HomeTaskPiggyBankData data)
	{
		data = Services.OpenPiggyBank;
		return data != null;
	}

	[SerializeField]
	private ActivityPiggyBankStarFlyAndNumberEffectContent mActivityPiggyBankStarFlyAndNumberEffectContent;

	[SerializeField]
	private List<TaskType> mTaskTypes = new List<TaskType>
	{
		TaskType.Daily,
		TaskType.Weekly
	};

	private ProfessionResourceOperationBag mDisposableBag;

	private CancellationTokenSource mStarAnimationCts;

	private long mDisplayedScore;

	private IDisposable mAwardRegistration;

	private void OnEnable()
	{
		mDisposableBag = new ProfessionResourceOperationBag();
		mStarAnimationCts = new CancellationTokenSource();
		mDisposableBag.Add(Services.SubscribeAwardItemDisappear(OnAwardItemDisappear));
		Services.OnItemCountUpdate += OnItemCountUpdate;
		mDisposableBag.Add(Services.SubscribePiggyBankUpdate(OnPiggyBankDataUpdate));
		mDisplayedScore = (TryGetPiggyBank(out var data) ? data.TotalSavedCount : 0);
		mActivityPiggyBankStarFlyAndNumberEffectContent.FlickerCounter.SetNumber(mDisplayedScore, still: true);
		mAwardRegistration = Services.RegisterAwardHandler(HandleAward);
	}

	private void OnDisable()
	{
		mAwardRegistration?.Dispose();
		mAwardRegistration = null;
		if (Services != null)
		{
			Services.OnItemCountUpdate -= OnItemCountUpdate;
		}
		mDisposableBag.Dispose();
		mStarAnimationCts.Cancel();
		mStarAnimationCts.Dispose();
		mStarAnimationCts = null;
	}

	private bool HandleAward(HomeTaskActivityAward msg)
	{
		if (msg?.SourceData == null || !IsStarFlyAnimationSource(msg.SourceData))
		{
			return false;
		}
		if (!TryGetPiggyBank(out var data) || data.Info == null)
		{
			return false;
		}
		Services.ShowPiggyAwards(msg, data.Info.PiggyItemId);
		return true;
	}

	private void OnItemCountUpdate(HomeTaskActivityItemData itemData, long preCount, object sourceData)
	{
		if (itemData != null && TryGetPiggyBank(out var data) && data.Info != null && itemData.Id == data.Info.PiggyItemId && (sourceData == null || !Services.IsPiggyBankRewardSource(sourceData)) && !IsStarFlyAnimationSource(sourceData))
		{
			long totalSavedCount = data.TotalSavedCount;
			if (totalSavedCount != mDisplayedScore)
			{
				mActivityPiggyBankStarFlyAndNumberEffectContent.SetNumberImmediately(totalSavedCount);
				mDisplayedScore = totalSavedCount;
			}
		}
	}

	private void OnPiggyBankDataUpdate(HomeTaskPiggyBankData piggyBankData)
	{
		if (piggyBankData != null && TryGetPiggyBank(out var data) && data.ActivityId == piggyBankData.ActivityId && data.IsClaimed)
		{
			long totalSavedCount = data.TotalSavedCount;
			if (totalSavedCount != mDisplayedScore)
			{
				mActivityPiggyBankStarFlyAndNumberEffectContent.SetNumberImmediately(totalSavedCount);
				mDisplayedScore = totalSavedCount;
			}
		}
	}

	private void OnAwardItemDisappear(HomeTaskActivityAwardItem item)
	{
		if (item != null && !((Object)(object)item.View == (Object)null) && IsStarFlyAnimationSource(item.SourceData) && TryGetPiggyBank(out var data) && item.AwardId == data.Info.PiggyItemId)
		{
			long totalSavedCount = data.TotalSavedCount;
			UniTaskExtensions.Forget(mActivityPiggyBankStarFlyAndNumberEffectContent.PlayAnimation(item.View.transform, mDisplayedScore, totalSavedCount));
			mDisplayedScore = totalSavedCount;
		}
	}

	private bool IsStarFlyAnimationSource(object sourceData)
	{
		return Services.IsTaskStarFlySource(sourceData, mTaskTypes);
	}
}

}
