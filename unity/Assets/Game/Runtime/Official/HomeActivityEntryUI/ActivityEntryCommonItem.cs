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

public class ActivityEntryCommonItem : ActivityEntryBaseItem
{
	[SerializeField]
	private ActivityEntryBaseClicker mEntryClicker;

	[SerializeField]
	private ActivityEntryBaseHandler mEntryHandler;

	[SerializeField]
	private StateSwitcherBool mIsLimitStateSwitcher;

	[SerializeField]
	private MultiLanguageText mMainTitleText;

	[SerializeField]
	private MultiLanguageText mSubTitleText;

	[SerializeField]
	protected ShowRemainTimeInfo mDataTime;

	[SerializeField]
	private Button mEntryBtn;

	[SerializeField]
	private List<ActivitySingerEntryRedDot> mActivitySingerEntryRedDots;

	[SerializeField]
	private TipDotNodeLinker mNodeLinker;

	[SerializeField]
	private TipDotActivityEntryBinderSO mEntryNodeBinder;

	[SerializeField]
	private string mDataTimeKey = "ui_activity_remainTime";

	[SerializeField]
	private string mNavigateKey;

	[SerializeField]
	private int mActivityType;

	public IHomeActivityEntryServices Services { get; set; }
	private IHomeActivityEntryData Data => (IHomeActivityEntryData)mActivityEntryData;

	public string GetMainTitleKey(ActivityEntryType activityEntryType, int id)
	{
		return Services.GetEntryMainTitleKey(activityEntryType, id);
	}

	public string GetSubTitleKey(ActivityEntryType activityEntryType, int id)
	{
		return Services.GetEntrySubTitleKey(activityEntryType, id);
	}

	private void Awake()
	{
		((UnityEvent)mEntryBtn.onClick).AddListener((UnityAction)OnClickEntry);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		if ((Object)(object)mEntryHandler != (Object)null)
		{
			mEntryHandler.InitData(Data);
		}
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		ClearRedDot();
		base.OnDisableAndInited();
	}

	protected override void OnDestroy()
	{
		((UnityEvent)mEntryBtn.onClick).RemoveListener((UnityAction)OnClickEntry);
		base.OnDestroy();
	}

	public virtual void Refresh()
	{
		mIsLimitStateSwitcher.SetState(IsLimit());
		string key = (string.IsNullOrEmpty(Data.CustomMainTitleKey) ? GetMainTitleKey(Data.Type, Data.Id) : Data.CustomMainTitleKey);
		mMainTitleText.SetKey(key);
		mSubTitleText.SetKey(GetSubTitleKey(Data.Type, Data.Id));
		RefreshTime();
		RefreshRedDot();
	}

	private void RefreshRedDot()
	{
		if (!mIsShowTipDot)
		{
			return;
		}
		foreach (ActivitySingerEntryRedDot mActivitySingerEntryRedDot in mActivitySingerEntryRedDots)
		{
			mActivitySingerEntryRedDot.SetActivityEntryData(Data);
		}
		TipDotGraphNode node = mEntryNodeBinder.GetNode(Data.Type, Data.Id);
		if ((Object)(object)node != (Object)null)
		{
			TipDotNodeKey nodeKey = node.GetNodeKey();
			mNodeLinker.SetNodeKey(new TipDotNodeKey(nodeKey.GraphName, nodeKey.NodeName, new ActivityNodeInstanceInfo(Data.Id)));
		}
	}

	private void ClearRedDot()
	{
		foreach (ActivitySingerEntryRedDot mActivitySingerEntryRedDot in mActivitySingerEntryRedDots)
		{
			mActivitySingerEntryRedDot.SetActivityEntryData(null);
		}
	}

	protected virtual bool IsShowTime()
	{
		return Data.EndDateTime.HasValue;
	}

	protected void RefreshTime()
	{
		bool isShow = IsShowTime();
		RefreshTimeImpl(isShow);
	}

	protected virtual void RefreshTimeImpl(bool isShow)
	{
		((Component)mDataTime).gameObject.SetActive(isShow);
		if (isShow)
		{
			DateTime dateTime = Services.Now;
			if ((Data.EndDateTime - dateTime).Value.Ticks > 0)
			{
				((Component)mDataTime).gameObject.SetActive(true);
				string customKey = (string.IsNullOrEmpty(Data.CustomTimeKey) ? mDataTimeKey : Data.CustomTimeKey);
				mDataTime.Init(Data.EndDateTime.Value, 1f, customKey, ETimeSpanFormatType.Brief);
			}
			else
			{
				mDataTime.Stop();
				((Component)mDataTime).gameObject.SetActive(false);
			}
		}
	}

	protected void OnClickEntry()
	{
		if (Services.CheckActivityDisabled(mActivityType, Data.Id))
		{
			Services.ShowError(53872, null, false);
		}
		else if ((Object)(object)mEntryClicker != (Object)null)
		{
			mEntryClicker.OnClick(Data);
		}
		else if (!string.IsNullOrEmpty(mNavigateKey))
		{
			Services.Navigate(mNavigateKey, NavigateCallback);
		}
		else
		{
			Data.FireActivityEntryClick();
		}
	}

	private void NavigateCallback(NavigateResult ret)
	{
		if (!ret.IsSuccess && Services.IsValidNavigateTip(ret.TipMsg))
		{
			Services.BroadcastNavigateTip(ret.TipMsg);
		}
	}

	private bool IsLimit()
	{
		return true;
	}
}

}
