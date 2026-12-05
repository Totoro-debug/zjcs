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

public class ActivityEntryWrapper : UIBase
{
	[SerializeField]
	private RectTransform mEntryItemSlot;

	private IHomeActivityEntryData mActivityEntryData;

	private IActivityEntryItemPool mActivityEntryItemPool;

	private ActivityEntryBaseItem mItem;

	public void Init(IHomeActivityEntryData activityEntryData, IActivityEntryItemPool activityEntryItemPool)
	{
		InitWrapper(() =>
		{
			mActivityEntryData = activityEntryData;
			mActivityEntryItemPool = activityEntryItemPool;
		});
	}

	public void Clear()
	{
		if (!((Object)(object)mItem == (Object)null))
		{
			mActivityEntryItemPool.ReturnActivityEntryItem(mItem);
			mItem = null;
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Clear();
		mItem = mActivityEntryItemPool.GetActivityEntryItem(this, mActivityEntryData);
		((Component)mItem).transform.SetParent((Transform)(object)mEntryItemSlot);
		((Component)mItem).transform.localPosition = Vector3.zero;
		mItem.Init(mActivityEntryData);
	}

	protected override void OnDisableAndInited()
	{
		Clear();
		ResetInitState();
		base.OnDisableAndInited();
	}
}

}
