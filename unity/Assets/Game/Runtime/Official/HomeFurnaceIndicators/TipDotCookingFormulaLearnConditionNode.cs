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

[Serializable]
public class TipDotCookingFormulaLearnConditionNode : TipDotConditionNodeBase
{
    [NonSerialized] public IFurnaceTipNodeServices Services;

	public override void Init()
	{
		base.Init();
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	public override void Release()
	{
		if (Services.Player != null)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.Release();
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData)
	{
		if (itemData != null && Services.ItemType(itemData.Info) == (int)ItemType.CookingFormula)
		{
			SetDirty();
		}
	}

	public override bool CheckShowTip()
	{
		if (!Services.HasFurnace)
		{
			return false;
		}
		IReadOnlyCollection<PlayerItemDataWrap> readOnlyCollection = Services.Player.FindItemsByItemType(ItemType.CookingFormula);
		if (readOnlyCollection.Count <= 0)
		{
			return false;
		}
		CookingInfoParser cookingInfoParser = Services.Catalog;
		foreach (PlayerItemDataWrap item in readOnlyCollection)
		{
			if (cookingInfoParser.Formula2CookingLookup.TryGetValue(item.Id, out var value) && cookingInfoParser.Get(value).IsLimit(Services.Player))
			{
				return true;
			}
		}
		return false;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotCookingFormulaLearnConditionNode tipDotCookingFormulaLearnConditionNode = new TipDotCookingFormulaLearnConditionNode();
		tipDotCookingFormulaLearnConditionNode.Fill(this);
		return tipDotCookingFormulaLearnConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotCookingFormulaLearnConditionNode tipDotCookingFormulaLearnConditionNode = source as TipDotCookingFormulaLearnConditionNode;
		if (tipDotCookingFormulaLearnConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotCookingFormulaLearnConditionNode);
	}

	public void Fill(TipDotCookingFormulaLearnConditionNode obj)
	{
	}
}
}
