// Fixed official furnace entry controls; explicit shared role services.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using RedDotItemBase = Zjcs.Official.ProfessionUI.ProfessionRedDotItemBase;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using AwardSourceData = System.Object;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
namespace Zjcs.Official.HomeFurnaceIndicators {

public class CookingEntryNewMarkItem : RedDotItemBase
{
    public IFurnaceIndicatorServices Services { private get; set; }

	public List<CookingType> EffectType;

	private List<CookingInfo> mUnlockedList = new List<CookingInfo>();

	private IDisposable mEventDisposable;



	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mEventDisposable = null;
		mEventDisposable = Services.SubscribeNewMarks(OnNewMarkUpdate);
	}

	protected override void OnDisableAndInited()
	{
		mEventDisposable?.Dispose();
		base.OnDisableAndInited();
	}

	private void OnNewMarkUpdate()
	{
		SetDirty();
	}

	public override bool ShowRedDot()
	{
		foreach (CookingType item in EffectType)
		{
			Services.GetUnlockedCookingByEffectType((int)item, Services.Player, ref mUnlockedList);
			if (mUnlockedList.Count <= 0)
			{
				return false;
			}
			foreach (CookingInfo mUnlocked in mUnlockedList)
			{
				if (Services.NewMarks.IsNew(mUnlocked.Id))
				{
					return true;
				}
			}
		}
		return false;
	}
}
}
