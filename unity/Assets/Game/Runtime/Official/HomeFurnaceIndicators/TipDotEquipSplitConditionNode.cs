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
public class TipDotEquipSplitConditionNode : TipDotConditionNodeBase
{
    [NonSerialized] public IFurnaceEquipmentSplitServices EquipmentSplit;
    private IFurnaceEquipmentSplitServices Services => EquipmentSplit ?? throw new InvalidOperationException("Bind original furnace split tip owner before init.");

	public override void Init()
	{
		base.Init();
		Services.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		Services.OnEquipUpdate += MainPlayer_OnEquipUpdate;
		Services.OnSplitItem += MainPlayer_OnSplitItem;
		Services.OnEquipLockedUpdate += MainPlayer_OnEquipLockedUpdate;
	}

	public override void Release()
	{
		if (EquipmentSplit != null)
		{
			Services.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
			Services.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
			Services.OnSplitItem -= MainPlayer_OnSplitItem;
			Services.OnEquipLockedUpdate -= MainPlayer_OnEquipLockedUpdate;
		}
		base.Release();
	}

	private void MainPlayer_OnEquipLockedUpdate(ulong arg1, bool arg2)
	{
		SetDirty();
	}

	private void MainPlayer_OnSplitItem(IDictionary<int, long> _)
	{
		SetDirty();
	}

	private void MainPlayer_OnEquipUpdate(EquipPos pos, ulong index, ulong toItemIndex)
	{
		SetDirty();
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData)
	{
		if (itemData != null && Services.EquipTypes.Contains(Services.ItemType(itemData.Info)))
		{
			SetDirty();
		}
	}

	public override bool CheckShowTip()
    {
        int count = 0;
        if (Services.IsFunctionLimited(87)) return false;
        foreach (int itemType in Services.EquipTypes)
        {
            int equipPosition = Services.EquipPositionForType(itemType);
            IReadOnlyCollection<PlayerItemDataWrap> items = Services.FindEquipmentByType(itemType);
            bool canEquip = Services.CanEquip(Services.Profession, itemType, equipPosition) == 0;
            if (!Services.TryGetEquipped(equipPosition, out var worn) & canEquip) return false;
            long wornScore = Services.EquipScore(worn, out long blessScore);
            foreach (PlayerItemDataWrap item in items)
            {
                ulong index = Services.ItemIndex(item);
                if ((worn == null || index != Services.ItemIndex(worn)) && !Services.IsEquipLocked(index)
                    && (!canEquip || Services.EquipScore(item, out blessScore) < wornScore)) count++;
            }
        }
        return count >= Services.EquipSplitRedDotThreshold;
    }

	public override TipDotNodeBase Clone()
	{
		TipDotEquipSplitConditionNode tipDotEquipSplitConditionNode = new TipDotEquipSplitConditionNode();
		tipDotEquipSplitConditionNode.Fill(this);
		return tipDotEquipSplitConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotEquipSplitConditionNode tipDotEquipSplitConditionNode = source as TipDotEquipSplitConditionNode;
		if (tipDotEquipSplitConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotEquipSplitConditionNode);
	}

	public void Fill(TipDotEquipSplitConditionNode obj)
	{
	}
}
}
