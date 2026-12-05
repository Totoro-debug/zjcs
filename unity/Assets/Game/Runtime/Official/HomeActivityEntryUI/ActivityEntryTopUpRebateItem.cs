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

public class ActivityEntryTopUpRebateItem : ActivityEntryCommonItem
{
	protected override bool IsShowTime()
	{
		if (!((IHomeActivityEntryData)mActivityEntryData).EndDateTime.HasValue)
		{
			return false;
		}
		DateTime value = ((IHomeActivityEntryData)mActivityEntryData).EndDateTime.Value;
		if (Services.Now.AddDays(Services.TopUpRebateShowTimeBeforeEndDays) < value)
		{
			return false;
		}
		return true;
	}

	protected override void RefreshTimeImpl(bool isShow)
	{
		base.RefreshTimeImpl(isShow);
		if (isShow)
		{
			DateTime value = ((IHomeActivityEntryData)mActivityEntryData).EndDateTime.Value;
			if (Services.Now >= value)
			{
				((Component)mDataTime).gameObject.SetActive(false);
				mDataTime.SetCustomText("pay_top_up_rebate_statistic_end");
			}
		}
	}
}

}
