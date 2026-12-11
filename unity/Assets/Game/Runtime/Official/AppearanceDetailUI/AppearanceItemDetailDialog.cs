// Fixed official source current source; original appearance detail controller.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.AppearanceDetailUI
{
public class AppearanceItemDetailDialog : UIBase, IItemDetailDialog
{
    private IAppearanceItemDetailServices services;
    private IAppearanceItemDetailServices Services => services
        ?? throw new InvalidOperationException("Bind the original appearance detail services.");
    public void Bind(IAppearanceItemDetailServices value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance detail.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private ItemDetailDialog mItemDetailDialog;

	[SerializeField]
	private ItemDetailDialogSexGo mSexGo;

	[SerializeField]
	private WorldMultiLanguageText mAppearanceValueText;

	[SerializeField]
	private Button mTryDressBtn;

	[SerializeField]
	private WorldStateSwitcher<bool> mIsShowFashion;

	private int mItemId;

	public void Init(int itemId, long requireCount = 0L)
	{
		mItemId = itemId;
		mItemDetailDialog.Init(itemId, requireCount);
		mSexGo.Init(itemId);
		Refresh();
	}

	public void Init(IProfessionItemData itemData, long requireCount = 0L)
	{
		mItemId = itemData.Id;
		mItemDetailDialog.Init(itemData, requireCount);
		mSexGo.Init(itemData.Id);
		Refresh();
	}

	private void Refresh()
	{
		SetAppearanceValueText(mItemId);
	}

	private void SetAppearanceValueText(int itemId)
	{
		ItemInfo itemInfo = Services.GetItemInfo(itemId);
		bool flag = true;
		if (itemInfo.PartInfo is AppendAppearanceInfo)
		{
			bool flag2 = Services.HasConfigFashionExp(itemInfo.ClassId, itemInfo.ItemType, itemInfo.Quality);
			long configFashionExp = Services.GetConfigFashionExp(itemInfo.ClassId, itemInfo.ItemType, itemInfo.Quality);
			flag = Services.IsTimeLimit(itemInfo) || !flag2 || configFashionExp <= 0;
			if (!flag)
			{
				mAppearanceValueText.SetKey("+{0}", configFashionExp);
			}
		}
		mIsShowFashion.SetState(!flag);
	}

	protected override void OnEnable()
	{


		base.OnEnable();
		mTryDressBtn.onClick.AddListener(OnTryDressClick);
	}

	protected override void OnDisable()
	{


		mTryDressBtn.onClick.RemoveListener(OnTryDressClick);
		base.OnDisable();
	}

	private void OnTryDressClick()
	{
		if (Services.GetAppearanceCanUseBySex(mItemId, Services.Sex))
		{
			Services.PopupPreviewAppearance(mItemId);
		}
		else
		{
			Services.SystemMessage("ui_appearance_gift_not_try");
		}
	}
}
}
