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
public class TipDotItemSplitConditionNode : TipDotConditionNodeBase
{
    [NonSerialized] public IFurnaceEquipmentTipServices Services;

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
		if (itemData != null && Services.EquipmentSplit.BlueDotSplitTypes.Contains(Services.ItemType(itemData.Info)))
		{
			SetDirty();
		}
	}

	public override bool CheckShowTip()
    {
        IFurnaceEquipmentSplitServices service = Services.EquipmentSplit;
        IReadOnlyCollection<PlayerItemDataWrap> items = service.FindBlueDotSplitItems();
        if (service.BlueDotSplitTypes.Contains(service.TreasurePieceItemType) && service.HasTreasurePieceCanSplit) return true;
        foreach (var item in items)
            if (service.ItemType(item.Info) != service.TreasurePieceItemType && service.CanSplitBlueDotItem(item)) return true;
        return false;
    }

	public override TipDotNodeBase Clone()
	{
		TipDotItemSplitConditionNode tipDotItemSplitConditionNode = new TipDotItemSplitConditionNode();
		tipDotItemSplitConditionNode.Fill(this);
		return tipDotItemSplitConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotItemSplitConditionNode tipDotItemSplitConditionNode = source as TipDotItemSplitConditionNode;
		if (tipDotItemSplitConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotItemSplitConditionNode);
	}

	public void Fill(TipDotItemSplitConditionNode obj)
	{
	}
}
}
