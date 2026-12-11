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

public class CookingEntryRedDotItem : RedDotItemBase
{
    public IFurnaceIndicatorServices Services { private get; set; }

	public List<CookingType> CookingEffectTypes;

	private List<CookingInfo> mCookingInfos = new List<CookingInfo>();

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	protected override void OnDisableAndInited()
	{
		if (Services.Player != null)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.OnDisableAndInited();
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData)
	{
		SetDirty();
	}

	public override bool ShowRedDot()
	{
		bool flag = false;
		foreach (CookingType cookingEffectType in CookingEffectTypes)
		{
			flag = CheckCookingRedDotShow(cookingEffectType);
			if (flag)
			{
				break;
			}
		}
		return flag;
	}

	private bool CheckCookingRedDotShow(CookingType type)
	{
		return type switch
		{
			CookingType.Recovery => CheckRecoveryCookingRedDotShow(),
			CookingType.Buff => IsHaveTargetTypeCookingCanMake(type),
			_ => false,
		};
	}

	private bool CheckRecoveryCookingRedDotShow()
	{
		Player mainPlayer = Services.Player;
		CookingInfoParser cookingInfoParser = Services.Catalog;
		int bestUnlockedRecoveryCookingId = cookingInfoParser.GetBestUnlockedRecoveryCookingId(mainPlayer);
		if (mainPlayer.GetItemAmount(bestUnlockedRecoveryCookingId) >= Services.CookingRecoveryCountThreshold)
		{
			return false;
		}
		return cookingInfoParser.Get(bestUnlockedRecoveryCookingId).CanMake(mainPlayer);
	}

	private bool IsHaveTargetTypeCookingCanMake(CookingType type)
	{
		Services.GetUnlockedCookingByEffectType((int)type, Services.Player, ref mCookingInfos);
		bool result = false;
		foreach (CookingInfo mCookingInfo in mCookingInfos)
		{
			if (mCookingInfo.CanMake(Services.Player))
			{
				result = true;
				break;
			}
		}
		return result;
	}
}
}
