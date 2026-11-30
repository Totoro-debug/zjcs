// Complete current official declaration; local player/resource/service boundaries only.
using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
namespace Zjcs.Official.EquipmentUI
{
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class EquipLockUI : ItemIconAttachmentCell
{
	public GameObject LockedObj;

	public GameObject UnlockObj;

	public Button LockBtn;

	private ulong mItemIndex;
	public IEquipmentIconServices Services { get; set; }

	private void Awake()
	{


		if ((Object)(object)LockBtn != (Object)null)
		{
			((UnityEvent)LockBtn.onClick).AddListener((UnityAction)OnLockBtnClick);
		}
	}

	public void Init(ulong itemIndex)
	{
		InitWrapper(() =>
		{
			mItemIndex = itemIndex;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.Player.OnEquipLockedUpdate += MainPlayer_OnEquipLockedUpdate;
		RefreshLockedUI();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.Player != null)
		{
			Services.Player.OnEquipLockedUpdate -= MainPlayer_OnEquipLockedUpdate;
		}
		base.OnDisableAndInited();
	}

	private void MainPlayer_OnEquipLockedUpdate(ulong arg1, bool arg2)
	{
		if (arg1 == mItemIndex)
		{
			RefreshLockedUI();
		}
	}

	private void OnLockBtnClick()
	{
		bool locked = Services.Player.IsEquipLocked(mItemIndex);
		Services.SetEquipLocked(mItemIndex, !locked, (object rep, int ec) =>
		{
			if (!locked)
			{
				Services.SystemMessage("ui_tip_equip_lock");
			}
			else
			{
				Services.SystemMessage("ui_tip_equip_unlock");
			}
			RefreshLockedUI();
		});
	}

	private void RefreshLockedUI()
	{
		bool flag = Services.Player.IsEquipLocked(mItemIndex);
		if ((Object)(object)LockedObj != (Object)null)
		{
			LockedObj.SetActive(flag);
		}
		if ((Object)(object)UnlockObj != (Object)null)
		{
			UnlockObj.SetActive(!flag);
		}
	}
}

}
