// Original official controller adapter; resource identity is resolved from installed assets.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.EquipmentUI;
using NonStackableGemData = Zjcs.Official.HomeGemMergeUI.HomeGemMergeItemData;
using ItemInfo = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeItemInfo;
using GemMergeInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRule;
using GemPartInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergePartInfo;
using GemType = System.Int32;
using Rank = System.Int32;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using PlayerCostMoneyContent = Zjcs.Official.HomeCurrencyWindowsUI.PlayerCostMoneyContent;
using AwardData = Zjcs.Official.HomeAwardUI.AwardData;
using PlayerMergeGemRequest = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRequest;
using PlayerAwardMsg = Zjcs.Official.HomeGemMergeUI.HomeGemMergeAward;
using PlayerItemDataWrap = Zjcs.Official.HomeGemMergeUI.HomeGemMergeStack;
using Player = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeEquipmentPlayer;
using PlayerEquip = System.Object;
using GemMergeInfoParser = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeCatalog;
using NavigateResult = Zjcs.Official.HomeGemMergeUI.HomeGemMergeNavigateResult;
namespace Zjcs.Official.HomeGemMergeUI {

public class GemMergePanelListPanelItem : UIBase, ILoopScrollItemRecyclable
{
    private IHomeGemMergeViewServices services;
    private IHomeGemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original gem merge controls before activation.");
    public void Configure(IHomeGemMergeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original gem merge controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	private enum IconStatus
	{
		Unselected,
		Selected,
		Locked,
		Full,
		MaxRank
	}

	[SerializeField]
	private Transform mSlot;

	private ItemIconGem mItemIcon;

	public NonStackableGemData myItemData;

	private IconStatus myIconStatus;

	private int myIconLockedReason;

	private bool mIsHighRankMergePanel;

	private const int LOCKED_REASON_NONE = 0;

	private const int LOCKED_REASON_INLAID = 1;

	private const int LOCKED_REASON_FULL = 2;

	private const int LOCKED_REASON_CLASS = 3;

	private const int LOCKED_REASON_HIGHRANK = 4;

	private const int LOCKED_REASON_DIFFERENT_SEASON = 5;

	private const int LOCKED_REASON_MAX_LEVEL = 6;

	private const int LOCKED_REASON_HIGH_RANK_DIFFERENT_SEASON = 7;

	private const int LOCKED_REASON_HIGH_RANK_DIFFERENT_TYPE = 8;

	private IReadOnlyList<int> mSelectedItems;

	private Action<GemMergePanelListPanelItem, bool> mSelectItem;



	private void Awake()
	{
	}

	public bool IsGemInlay()
	{
		return myItemData.IsEquiped;
	}

	public void OnRecycle()
	{
		if ((Object)(object)mItemIcon != (Object)null)
		{
			Services.RecycleIcon(mItemIcon);
			mItemIcon = null;
		}
	}

	private void SetItemIcon()
	{
		if ((Object)(object)mItemIcon == (Object)null)
		{
			mItemIcon = Services.GetIcon(myItemData.Info, mSlot) as ItemIconGem;
			mItemIcon.SetClickListener(OnItemIconClick);
		}
		else
		{
			mItemIcon.Init(myItemData.Info);
		}
		mItemIcon.ShowInlaid(myItemData.EquipPos, myItemData.IsEquiped);
		mItemIcon.SetBottomName();
	}

	private void OnItemIconClick(ItemIcon itemIcon)
	{
		if (myIconStatus == IconStatus.Locked || myIconStatus == IconStatus.Full || myIconStatus == IconStatus.MaxRank)
		{
			string text = Services.Text($"MergePanel.GemMerge_Error_{myIconLockedReason}");
			Services.Broadcast(text);
			return;
		}

		int gemLevelLimit = Services.GemLevelLimit;
		if (myItemData.Info.Rank + 1 > gemLevelLimit)
		{
			string text2 = Services.Text("MergePanel.GemMerge_FullLevel");
			Services.Broadcast(text2);
		}
		else if (myIconStatus == IconStatus.Selected)
		{
			DoUnSelect();
		}
		else if (myIconStatus == IconStatus.Unselected)
		{
			if (CheckTipCondition(this, out var minRank, out var maxRank))
			{
				PopConfirmDialog(minRank, maxRank);
			}
			else
			{
				DoSelect();
			}
		}
	}

	private void PopConfirmDialog(int rangeMinRank, int rangeMaxRank)
	{
		ItemInfo info = myItemData.Info;
		string text = Services.Text("ui_gem_merge_tip", info.Rank, rangeMinRank, rangeMaxRank);
		Services.Confirm(text, () => { DoSelect(); });
	}

	private void DoUnSelect()
	{
		myIconStatus = IconStatus.Unselected;
		mSelectItem(this, arg2: false);
		RefreshUI();
	}

	private void DoSelect()
	{
		myIconStatus = IconStatus.Selected;
		mSelectItem(this, arg2: true);
		RefreshUI();
	}

	public void Init(NonStackableGemData data, IReadOnlyList<int> selectedItems, Action<GemMergePanelListPanelItem, bool> selectItem, bool isHighRankMerge = false)
	{
		mSelectedItems = selectedItems;
		mSelectItem = selectItem;
		myItemData = data;
		mIsHighRankMergePanel = isHighRankMerge;
		(myIconStatus, myIconLockedReason) = GetIconStatus();
		SetItemIcon();
		RefreshUI();
	}

	public void RefreshUI()
	{
		if (myIconStatus == IconStatus.Unselected)
		{
			if (myItemData.Info.Rank < Services.LowRankGemRankLimit)
			{
				bool show = Services.CanGemMerge(myItemData);
				mItemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, show);
			}
			else
			{
				mItemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, show: false);
			}
		}
		else
		{
			mItemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, show: false);
		}
		mItemIcon.SetAttachment(ItemIconAttachmentType.GotTip, myIconStatus == IconStatus.Selected);
		mItemIcon.SetAttachment(ItemIconAttachmentType.Mask, myIconStatus == IconStatus.Locked || myIconStatus == IconStatus.MaxRank || myIconStatus == IconStatus.Full);
	}

	private bool CheckTipCondition(GemMergePanelListPanelItem item, out int minRank, out int maxRank)
	{
		minRank = 0;
		maxRank = 0;
		if (!mIsHighRankMergePanel)
		{
			return false;
		}
		if (mSelectedItems.Count >= 1)
		{
			return false;
		}
		if (item.IsGemInlay())
		{
			return false;
		}
		ItemInfo info = item.myItemData.Info;
		return Services.IsGemMergeMaterial(info.Rank, out minRank, out maxRank);
	}

	private (IconStatus, int) GetIconStatus()
	{
		foreach (int mSelectedItem in mSelectedItems)
		{
			if (mSelectedItem == myItemData.Index)
			{
				return (IconStatus.Selected, 0);
			}
		}
		_ = myItemData.Info.PartInfo;
		if (mSelectedItems.Count > 0)
		{
			if (myItemData.IsEquiped)
			{
				return (IconStatus.Locked, 1);
			}
			NonStackableGemData gemDataByIndex = Services.GetGemDataByIndex(mSelectedItems[0]);
			GemMergeInfo gemMergeInfo = Services.GetMergeRule(gemDataByIndex.Info.Rank + 1);
			GemPartInfo gemPartInfo = gemDataByIndex.Info.PartInfo as GemPartInfo;
			int itemId = Services.GetItemId(gemPartInfo.GemType, gemPartInfo.Rank, gemMergeInfo.NeedMaterialRank);
			if (mIsHighRankMergePanel)
			{
				if (Services.IsMaxGemRank(gemDataByIndex.Info))
				{
					return (IconStatus.Locked, 6);
				}
				if (gemMergeInfo != null && mSelectedItems.Count >= gemMergeInfo.AllRequireCount)
				{
					return (IconStatus.Full, 2);
				}
				if (myItemData.Info.LimitRank != gemDataByIndex.Info.LimitRank)
				{
					return (IconStatus.Locked, 7);
				}
				if (myItemData.Info.Rank != gemMergeInfo.NeedMaterialRank)
				{
					return (IconStatus.Locked, 8);
				}
				if (myItemData.Info.ClassId != itemId)
				{
					return (IconStatus.Locked, 8);
				}
			}
			else
			{
				if (Services.IsMaxGemRank(gemDataByIndex.Info))
				{
					return (IconStatus.Locked, 6);
				}
				if (gemMergeInfo.IsHighRankMerge)
				{
					return (IconStatus.MaxRank, 4);
				}
				if (gemMergeInfo != null && mSelectedItems.Count >= gemMergeInfo.AllRequireCount)
				{
					return (IconStatus.Full, 2);
				}
				if (myItemData.Info.LimitRank != gemDataByIndex.Info.LimitRank)
				{
					return (IconStatus.Locked, 5);
				}
				if (myItemData.Info.Rank != gemMergeInfo.NeedMaterialRank)
				{
					return (IconStatus.Locked, 3);
				}
				if (myItemData.Info.ClassId != itemId)
				{
					return (IconStatus.Locked, 3);
				}
			}
		}
		return (IconStatus.Unselected, 0);
	}
}
}
