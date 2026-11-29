// Selected original decoration card; typed player services only.
using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
namespace Zjcs.Official.HomeDecorationUI
{

public class HomeSkinItem : UIBase, IHomeDecorationItemNewMark
{
	public ItemIconHomeSkin ItemIcon;

	public WorldStateSwitcher<bool> NewMarkStateSwitcher;


	private Func<HomeSkinItemInfo, bool> mCanSelect;

	private Action<HomeSkinItemInfo> mOnSelect;

	private HomeSkinItemInfo mItemInfo;

	private bool mShowNewMark;

	private bool mEquip;

	private bool mSelect;

	public IHomeDecorationItemServices Services { private get; set; }


	public HomeSkinItemInfo ItemInfo => mItemInfo;

	public void Init(HomeSkinItemInfo info, bool isEquip, bool isSelect, Func<HomeSkinItemInfo, bool> canSelect, Action<HomeSkinItemInfo> onSelect)
	{
		InitWrapper(() =>
		{
			mItemInfo = info;
			mEquip = isEquip;
			mSelect = isSelect;
			mCanSelect = canSelect;
			mOnSelect = onSelect;
		});
	}

	protected override void OnEnableAndInited()
	{
		//IL_000c: Unknown result type (might be due to invalid IL or missing references)
		base.OnEnableAndInited();
		UpdateSelectStatus();
		UpdateItem();
		Services.Register(this);
	}

	protected override void OnDisableAndInited()
	{
		RemoveNewMark();
		Services.UnRegister(this);
		mShowNewMark = false;
		base.OnDisableAndInited();
	}

	private void OnClick(ItemIcon item)
	{
		if ((mCanSelect == null || mCanSelect(mItemInfo)) && !mSelect)
		{
			mSelect = true;
			mOnSelect?.Invoke(mItemInfo);
			UpdateSelectStatus();
		}
	}

	private void UpdateItem()
	{
		ItemIcon.Init(mItemInfo.ItemInfo);
		ItemIcon.SetBottomName();
		ItemIcon.SetClickListener(OnClick);
	}

	public void SetSelectStatus(bool isSelect)
	{
		if (mSelect != isSelect)
		{
			mSelect = isSelect;
			UpdateSelectStatus();
		}
	}

	private void UpdateSelectStatus()
	{
		ItemIcon.SetSelectStatus(mSelect);
		ItemIcon.SetEquipStatus(mEquip);
	}

	public void BeforeNewItemUpdate()
	{
		mShowNewMark = false;
	}

	public void OnNewItemUpdate(PlayerItemDataWrap itemData)
	{
		if (!mShowNewMark && mItemInfo.ItemInfo.ClassId == itemData.Info.ClassId)
		{
			mShowNewMark = Services.CanShowNewMark(itemData.Info);
		}
	}

	public void AfterNewItemUpdate()
	{
		NewMarkStateSwitcher.SetState(mShowNewMark);
	}

	public void RemoveNewMark()
	{
		_ = mItemInfo;
		if (mShowNewMark)
		{
			PlayerItemDataWrap playerItemDataWrap = Services.FindItemsById(mItemInfo.ItemInfo.ClassId).First();
			Services.RemoveNewItem(playerItemDataWrap);
			NewMarkStateSwitcher.SetState(state: false);
		}
	}
}

}
