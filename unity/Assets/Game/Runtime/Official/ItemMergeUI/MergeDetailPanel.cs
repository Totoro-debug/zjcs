// Complete original merge controller; application services explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.ItemFilterListUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using Object = UnityEngine.Object;
namespace Zjcs.Official.ItemMergeUI {

public class MergeDetailPanel : UIBase
{
    private IItemMergeViewServices services;
    private IItemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original merge UI services before initialization.");
    public void Configure(IItemMergeViewServices value) { services = value ?? throw new ArgumentNullException(nameof(value)); }

	public ItemIcon ProductItem;

	public SetCountSlider SetCountSlider;

	public PlayerUseItemContent UseItemContent;

	private int mItemId;

	private long mRequireCount;

	private long mCanMergeAmount;

	private bool mMergeMoneyEnough;

	private void Awake()
	{
		SetCountSlider.OnCurrentCountUpdate += SetCountSlider_OnCurrentCountUpdate;
		UseItemContent.SetUseItemBtnHandler(OnMergeBtnClick);
	}

	protected override void OnDestroy()
	{
		base.OnDestroy();
		SetCountSlider.OnCurrentCountUpdate -= SetCountSlider_OnCurrentCountUpdate;
	}

	private void SetCountSlider_OnCurrentCountUpdate(long obj)
	{
		RefreshSelectedAmount();
	}

	protected override void OnEnableAndInited()
	{
		Services.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		Services.RegisterRewardHandler(HandleReward);
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.AwardManagerAvailable)
		{
			Services.RemoveRewardHandler(HandleReward);
		}
		if (Services.PlayerAvailable)
		{
			Services.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
	}

	private void MainPlayer_OnItemCountUpdate(IProfessionItemData itemData, long preCount, object sourceData)
	{
		foreach (KeyValuePair<int, int> material in Services.Rules.Get(mItemId).Materials)
		{
			if (material.Key == itemData.Id)
			{
				Refresh();
				break;
			}
		}
	}

	public void Init(int itemId, long requireCount = 0L)
	{
		InitWrapper(() =>
		{
			mItemId = itemId;
			mRequireCount = requireCount;
		});
	}

	private void Refresh()
	{
		mCanMergeAmount = Services.Rules.CalcCanMergeAmout(Services.Player, mItemId);
		IItemMergeViewLimit functionLimitInfo = Services.GetLimit(mItemId);
		bool flag = false;
		if (functionLimitInfo != null)
		{
			flag = !functionLimitInfo.IsMet(Services.Player);
		}
		if (flag)
		{
			ItemMergeViewText limitTextWrap = functionLimitInfo.GetLimitText();
			UseItemContent.CannotMakeText.SetKey(limitTextWrap.Key, limitTextWrap.Args);
			mCanMergeAmount = 0L;
			UseItemContent.SetUseItemState(PlayerUseItemContent.UseItemState.Limit);
		}
		else
		{
			UseItemContent.SetUseItemState(PlayerUseItemContent.UseItemState.Normal);
		}
		long num = 1L;
		if (mRequireCount != 0L)
		{
			long itemAmount = Services.Player.GetItemAmount(mItemId);
			if (itemAmount < mRequireCount)
			{
				num = Math.Min(mRequireCount - itemAmount, mCanMergeAmount);
			}
		}
		SetCountSlider.Init(1L, (int)mCanMergeAmount, (int)num, 1L);
		RefreshSelectedAmount();
	}

	private void RefreshSelectedAmount()
	{
		mMergeMoneyEnough = true;
		Dictionary<int, long> materials = Services.Rules.GetMaterials(mItemId, Math.Max(1L, SetCountSlider.CurrentCount));
		ProductItem.Init(mItemId).SetCount((int)SetCountSlider.CurrentCount).SetBottomName();
		UseItemContent.Init(materials, SetMaterialItemIconRedDot);
	}

	private void OnMergeBtnClick()
	{
		if (!mMergeMoneyEnough)
		{
			Services.Broadcast("EquipPanel.MergeMoneyNotEnough");
			return;
		}
		if (mCanMergeAmount == 0L)
		{
			Services.Broadcast("EquipPanel.CannotMerge");
			return;
		}
		Services.Merge(mItemId, SetCountSlider.CurrentCount, Refresh);
	}

	private bool HandleReward(object msg)
    {
        if (!Services.IsMergeReward(msg)) return false;
        Services.ShowAward(msg, "MergePanel.AwardTitle");
        return true;
    }

	private void SetMaterialItemIconRedDot(List<ItemIcon> itemIcons)
	{
		OfficialItemMergeRules itemMergeInfoParser = Services.Rules;
		if (mCanMergeAmount != 0L || !itemMergeInfoParser.CanMerge(Services.Player, mItemId, recursion: true))
		{
			return;
		}
		ItemInfo itemInfo = Services.GetItem(mItemId);
		if (!Services.ShowCanMergeRedDot(Services.GetItemType(itemInfo)))
		{
			return;
		}
		foreach (ItemIcon itemIcon in itemIcons)
		{
			bool show = itemMergeInfoParser.CanMerge(Services.Player, itemIcon.myInfo.ClassId, recursion: true);
			itemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, show);
		}
	}
}

}
