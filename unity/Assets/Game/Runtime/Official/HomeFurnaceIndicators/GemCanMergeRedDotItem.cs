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

public class GemCanMergeRedDotItem : RedDotItemBase
{
    public IFurnaceIndicatorServices Services { private get; set; }



	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.OnCanMergeStateChanged.AddListener(Instance_OnCanMergeStateChanged);
	}

	protected override void OnDisableAndInited()
	{
		if (Services.GemManagerAvailable)
		{
			Services.OnCanMergeStateChanged.RemoveListener(Instance_OnCanMergeStateChanged);
		}
		base.OnDisableAndInited();
	}

	private void Instance_OnCanMergeStateChanged()
	{
		SetDirty();
	}

	public override bool ShowRedDot()
	{
		if (Services.GemMergeLimited)
		{
			return false;
		}
		if (!Services.GemManagerAvailable)
		{
			return false;
		}
		return Services.CanMergeState;
	}
}
}
