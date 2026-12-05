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

public class RedDotMutexItem : RedDotItemBase
{
	public List<RedDotItemBase> myItems;

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		foreach (RedDotItemBase myItem in myItems)
		{
			myItem.OnRedDotChanged += Go_OnRedDotChanged;
		}
	}

	protected override void OnDisableAndInited()
	{
		foreach (RedDotItemBase myItem in myItems)
		{
			myItem.OnRedDotChanged -= Go_OnRedDotChanged;
		}
		base.OnDisableAndInited();
	}

	private void Go_OnRedDotChanged(bool obj)
	{
		SetDirty();
	}

	public override void Refresh()
	{
		bool flag = false;
		ResetActive();
		for (int i = 0; i < myItems.Count; i++)
		{
			RedDotItemBase redDotItemBase = myItems[i];
			if (!flag && redDotItemBase.IsShow)
			{
				flag = true;
				if (!redDotItemBase.IsActive)
				{
					SetItemActive(redDotItemBase, isActived: true);
				}
			}
			else if (flag && redDotItemBase.IsActive)
			{
				SetItemActive(redDotItemBase, isActived: false);
			}
		}
	}

	private void ResetActive()
	{
		for (int i = 0; i < myItems.Count; i++)
		{
			RedDotItemBase item = myItems[i];
			SetItemActive(item, isActived: true);
		}
	}

	protected override void OnDestroy()
	{
		base.OnDestroy();
		for (int i = 0; i < myItems.Count; i++)
		{
			if (!((Object)(object)myItems[i] == (Object)null))
			{
				myItems[i].IsActive = true;
			}
		}
	}

	public virtual void SetItemActive(RedDotItemBase item, bool isActived)
	{
		item.IsActive = isActived;
		item.SetDirty();
	}
}

}
