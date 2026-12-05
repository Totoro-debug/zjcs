// Verified original controller; explicit dependency and serialization ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ActivityBattleUI;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ShowRemainTimeInfo = Zjcs.Official.WorldUI.WorldShowRemainTimeInfo;
using ETimeSpanFormatType = Zjcs.Official.WorldUI.WorldTimeSpanFormatType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using NavigateResult = Zjcs.Official.HomeActivityEntryUI.HomeActivityNavigateResult;
using StateSwitcherBool = Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;

namespace Zjcs.Official.HomeActivityEntryUI
{

public class ActivityEntryOverview : MonoBehaviour, LoopScrollDataSource, IActivityEntryItemPool
{
	[SerializeField]
	private RectTransform mPoolSlot;

	[SerializeField]
	private LoopScrollRect mLoopScrollRect;

	private Dictionary<(ActivityEntryType, int), ActivityEntryBaseItem> mEntryPools = new Dictionary<(ActivityEntryType, int), ActivityEntryBaseItem>();

	private Dictionary<(ActivityEntryType, int), ActivityEntryWrapper> mEntryBorrowRecord = new Dictionary<(ActivityEntryType, int), ActivityEntryWrapper>();

	[SerializeField]
	private int mCategoryType;

	private List<IHomeActivityEntryData> mEntryDatas = new List<IHomeActivityEntryData>();

	public IHomeActivityEntryServices Services { get; set; }

	private void Awake()
	{
		mLoopScrollRect.dataSource = this;
	}

	private void OnEnable()
	{
		Services.ActivitiesUpdated += OnActivitiesUpdate;
		Refresh();
	}

	private void OnDisable()
	{
		Services.ActivitiesUpdated -= OnActivitiesUpdate;
	}

	private void OnDestroy()
	{
		// Prefab handles belong to the local window resource scope.
	}

	private void OnActivitiesUpdate()
	{
		if (Services.HasPlayer)
		{
			Refresh();
		}
	}

	private void Refresh()
	{
		mEntryDatas.Clear();
		for (int i = 0; i < Services.ActivityEntryDatas.Count; i++)
		{
			IHomeActivityEntryData activityEntryData = Services.ActivityEntryDatas[i];
			if (activityEntryData.Info.ActivityCategoryType == mCategoryType)
			{
				mEntryDatas.Add(activityEntryData);
			}
		}
		mLoopScrollRect.totalCount = mEntryDatas.Count;
		mLoopScrollRect.RefillCells();
	}

	public void ProvideData(Transform transform, int idx)
	{
		((Component)transform).GetComponent<ActivityEntryWrapper>().Init(mEntryDatas[idx], this);
	}

	public ActivityEntryBaseItem GetActivityEntryItem(ActivityEntryWrapper activityEntryWrapper, IHomeActivityEntryData activityEntryData)
	{
		ActivityEntryBaseItem value = null;
		(ActivityEntryType, int) key = activityEntryData.GetKey();
		if (mEntryBorrowRecord.TryGetValue(key, out var value2))
		{
			value2.Clear();
			mEntryBorrowRecord.Remove(key);
		}
		if (!mEntryPools.TryGetValue(key, out value))
		{
			value = Services.InstantiateEntry(activityEntryData.Info.EntryPrefabPath, mPoolSlot);
		}
		((Component)value).gameObject.SetActive(true);
		mEntryPools.Remove(key);
		mEntryBorrowRecord.Add(key, activityEntryWrapper);
		return value;
	}

	public void ReturnActivityEntryItem(ActivityEntryBaseItem item)
	{
		(ActivityEntryType, int) key = item.ActivityEntryData.GetKey();
		((Component)item).gameObject.SetActive(false);
		((Component)item).transform.SetParent((Transform)(object)mPoolSlot);
		mEntryBorrowRecord.Remove(key);
		if (!mEntryPools.TryAdd(key, item))
		{
			Debug.LogError("EntryPools Return Id :" + item.ActivityEntryData.Id + " Type :" + item.ActivityEntryData.Type + " Is Repetition");
		}
	}
}

}
