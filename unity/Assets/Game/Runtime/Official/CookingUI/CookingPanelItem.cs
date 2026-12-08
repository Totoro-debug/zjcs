// Complete original cooking controller; application owners explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.EquipmentUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.CookingUI {

public class CookingPanelItem : UIBase, ILoopScrollItemRecyclable
{
    private ICookingViewServices services;
    private ICookingViewServices Services => services ?? throw new InvalidOperationException("Bind original cooking owners before initialization.");
    public void Configure(ICookingViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original cooking controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private GameObject mSelectGo;

	[SerializeField]
	private Transform mItemSlot;

	private int mId;

	private Action<int> mOnItemClickCallback;

	private Func<int, bool> mIsSelectedCallback;

	private Action<int, ItemIcon> mItemIconShowDelegate;

	private ItemIcon mItemIcon;
	private IProfessionMaterialServices ItemIconManager => Services.Icons;

	public void Init(int itemId, Action<int> onItemClickCallback, Func<int, bool> isSelectedCallback, Action<int, ItemIcon> itemIconShowDelegate)
	{
		InitWrapper(() =>
		{
			mId = itemId;
			mOnItemClickCallback = onItemClickCallback;
			mIsSelectedCallback = isSelectedCallback;
			mItemIconShowDelegate = itemIconShowDelegate;
		});
	}

	public void OnRecycle()
	{
		if (ItemIconManager != null)
		{
			ItemIconManager.RecycleIcon(mItemIcon);
			mItemIcon = null;
		}
	}

	private void SetItemIcon()
	{
		mItemIcon = ItemIconManager.TryReuseItemIcon(mItemIcon, mId, mItemSlot, Services.GetItem, info => (int)Services.GetItemType(info));
		mItemIcon.SetBottomName().SetClickListener(OnClick);
		mItemIconShowDelegate?.Invoke(mId, mItemIcon);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		SetItemIcon();
		mSelectGo.SetActive(mIsSelectedCallback(mId));
	}

	private void OnClick(ItemIcon item)
	{
		mOnItemClickCallback?.Invoke(mId);
	}
}

}
