// Fixed official source current source; original furnace decompose controller.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using UnityEngine.Serialization;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using PlayerItemDataWrap = Zjcs.Official.HomeDecomposeUI.HomeDecomposeItemData;
using Player = Zjcs.Official.HomeDecomposeUI.IHomeDecomposePlayer;
using ItemInfo = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemInfo;
using DecomposeItemComparer = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemComparer;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
using PlayerItemStatus = System.Int32;
using Rank = System.Int32;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeDecomposeUI {

public class DecomposePanelListItem : MonoBehaviour
{
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public ItemIcon ItemIcon;

	public ItemIcon OtherItemIcon;

	[SerializeField]
	private Button mButton;

	[SerializeField]
	private Button mPieceButton;

	[SerializeField]
	private WorldStateSwitcher<bool> mSelectedSwitcher;

	[SerializeField]
	private WorldStateSwitcher<bool> mIsEquipItemStateSwitcher;

	private PlayerItemDataWrap mItemData;

	private bool mIsChecked;

	private Action<PlayerItemDataWrap, bool> mOnToggleValueChanged;

	private Func<bool> mCheckSelectOverflowAndNotify;

	private bool mIsEquip;

	private UnityEvent<bool> onValueChanged = new UnityEvent<bool>();

	public bool IsChecked
	{
		get
		{
			return mIsChecked;
		}
		set
		{
			if (mIsChecked != value)
			{
				SetCheckedWithoutNotify(value);
				onValueChanged.Invoke(value);
			}
		}
	}

	private void Awake()
	{
		((UnityEvent)mButton.onClick).AddListener((UnityAction)OnBtnClick);
		((UnityEvent)mPieceButton.onClick).AddListener((UnityAction)OnBtnClick);
	}

	private void OnEnable()
	{
		Services.Player.OnEquipLockedUpdate += MainPlayer_OnEquipLockedUpdate;
		onValueChanged.AddListener((UnityAction<bool>)OnToggleValueChanged);
	}

	private void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnEquipLockedUpdate -= MainPlayer_OnEquipLockedUpdate;
		}
		onValueChanged.RemoveListener((UnityAction<bool>)OnToggleValueChanged);
		SetCheckedWithoutNotify(value: false);
		if ((Object)(object)ItemIcon != (Object)null)
		{
			ItemIcon.Clear();
		}
	}

	private void MainPlayer_OnEquipLockedUpdate(ulong arg1, bool arg2)
	{
		if ((arg1 == mItemData.ItemIndex) & arg2)
		{
			IsChecked = false;
		}
	}

	private void OnBtnClick()
	{
		if (mIsEquip)
		{
			if (Services.Player.IsEquipLocked(mItemData.ItemIndex))
			{
				Services.Broadcast("ui_decomposepanel_equip_locked_hint");
				return;
			}
			if (!IsChecked && mCheckSelectOverflowAndNotify())
			{
				return;
			}
		}
		IsChecked = !IsChecked;
	}

	public void Init(PlayerItemDataWrap itemData, bool isChecked, Action<PlayerItemDataWrap, bool> onToggleValueChanged, Func<bool> checkSelectOverflowAndNotify)
	{
		mCheckSelectOverflowAndNotify = checkSelectOverflowAndNotify;
		mOnToggleValueChanged = onToggleValueChanged;
		mItemData = itemData;
		SetCheckedWithoutNotify(isChecked);
		mIsEquip = Services.EquipTypes.Contains(itemData.Info.ItemType);
		if (!mIsEquip)
		{
			OtherItemIcon.Init(mItemData);
			OtherItemIcon.SetCount();
			OtherItemIcon.SetClickListener(PopupInfoDialog);
		}
		else
		{
			ItemIcon.Init(mItemData);
		}
		mIsEquipItemStateSwitcher.SetState(mIsEquip);
		ItemIcon.SetClickListener(PopupInfoDialog);
	}

	private void OnToggleValueChanged(bool isOn)
	{
		mOnToggleValueChanged(mItemData, isOn);
	}

	private void SetCheckedWithoutNotify(bool value)
	{
		mIsChecked = value;
		mSelectedSwitcher.SetState(value);
	}

	private void PopupInfoDialog(ItemIcon icon)
	{
		if (mIsEquip)
		{
			if (Services.Player.IsEquipItemCanEquiped(mItemData))
			{
                EquipPos targetPos = Services.GetEquipPosition(mItemData.Info.ItemType);
                Services.PopupEquipmentCompare(targetPos, mItemData.ItemIndex);
			}
			else
			{
				icon.PopupInfoDialog();
			}
		}
		else
		{
			icon.PopupInfoDialog();
		}
	}
}
}
