namespace Zjcs.Official.NpcAdventureUI
{
using System;
using System.Collections.Generic;
using ItemIcon = Zjcs.Official.ProfessionUI.ItemIcon;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Object = UnityEngine.Object;
using UnityEngine;

public abstract class SkillGridBase<T> : MonoBehaviour where T : Component
{
	public delegate void InitItemIconDelegate(ItemIcon icon, ItemType skillType, int skillSlot);

	[SerializeField]
	private T[] mActiveItemSlots;

	[SerializeField]
	private T[] mPassiveItemSlots;

	private InitItemIconDelegate mInitItemIcon;

	protected Action<ItemType> mOnClickEmptyIcon;

	private ItemIcon[] mInnerItemIcons;

	public IItemIconManager ItemIconManager { get; set; }

	private ItemIcon[] mItemIcons
	{
		get
		{
			if (mInnerItemIcons == null)
			{
				mInnerItemIcons = new ItemIcon[mActiveItemSlots.Length + mPassiveItemSlots.Length];
			}
			return mInnerItemIcons;
		}
	}

	public void Init(InitItemIconDelegate initItemIconFunc)
	{
		mInitItemIcon = initItemIconFunc;
	}

	public void OnDisable()
	{
		ItemIcon[] array = mItemIcons;
		foreach (ItemIcon itemIcon in array)
		{
			if ((Object)(object)itemIcon != (Object)null && ItemIconManager != null)
			{
				ItemIconManager.RecycleIcon(itemIcon);
			}
		}
		Array.Clear(mItemIcons, 0, mItemIcons.Length);
	}

	public void Refresh(Dictionary<ItemType, Dictionary<int, PlayerItemDataWrap>> skillDatas)
	{
		Refresh(ItemType.ActiveSkill, skillDatas.TryGetValue(ItemType.ActiveSkill, out var value) ? value : null);
		Refresh(ItemType.PassiveSkill, skillDatas.TryGetValue(ItemType.PassiveSkill, out var value2) ? value2 : null);
	}

	public void Refresh(ItemType skillType, Dictionary<int, PlayerItemDataWrap> itemDatas)
	{
		T[] itemSlots = GetItemSlots(skillType);
		for (int i = 0; i < itemSlots.Length; i++)
		{
			if (itemDatas != null && itemDatas.TryGetValue(i, out var value))
			{
				SetItemIcon(skillType, i, GetItemIcon(skillType, i, value));
			}
			else
			{
				SetItemIcon(skillType, i, GetItemIcon(skillType, i, null));
			}
		}
	}

	public void RefreshSlot(ItemType skillType, int skillSlot, PlayerItemDataWrap itemData)
	{
		if (IsSlotVaild(skillType, skillSlot))
		{
			SetItemIcon(skillType, skillSlot, GetItemIcon(skillType, skillSlot, itemData));
		}
	}

	public void SlotExchange(ItemType skillType, int fromSlot, int toSlot)
	{
		if (IsSlotVaild(skillType, fromSlot) && IsSlotVaild(skillType, toSlot))
		{
			ItemIcon itemIcon = GetItemIcon(skillType, fromSlot, GetItemIcon(skillType, toSlot).myItemData);
			SetItemIcon(skillType, toSlot, GetItemIcon(skillType, toSlot, GetItemIcon(skillType, fromSlot).myItemData));
			SetItemIcon(skillType, fromSlot, itemIcon);
		}
	}

	public void ResetSkillScale(ItemType skillType, Dictionary<int, PlayerItemDataWrap> itemDatas)
	{
		//IL_0022: Unknown result type (might be due to invalid IL or missing references)
		T[] itemSlots = GetItemSlots(skillType);
		for (int i = 0; i < itemSlots.Length; i++)
		{
			if (itemDatas != null && itemDatas.TryGetValue(i, out var _))
			{
				GetItemIcon(skillType, i).SetCountTextScale(ItemIcon.sTextScale);
			}
		}
	}

	public abstract void SetIconClick(ItemIcon itemIcon, ItemType itemType);

	private ItemIcon GetItemIcon(ItemType itemType, int skillSlot)
	{
		if (itemType == ItemType.PassiveSkill)
		{
			skillSlot += mActiveItemSlots.Length;
		}
		return mItemIcons[skillSlot];
	}

	private void SetItemIcon(ItemType itemType, int skillSlot, ItemIcon itemIcon)
	{
		if (itemType == ItemType.PassiveSkill)
		{
			skillSlot += mActiveItemSlots.Length;
		}
		if ((Object)(object)mItemIcons[skillSlot] != (Object)null)
		{
			ItemIconManager.RecycleIcon(mItemIcons[skillSlot]);
		}
		mItemIcons[skillSlot] = itemIcon;
		SetIconClick(itemIcon, itemType);
	}

	private bool IsSlotVaild(ItemType itemType, int skillSlot)
	{
		switch (itemType)
		{
		case ItemType.PassiveSkill:
			if (skillSlot >= 0)
			{
				return skillSlot < mPassiveItemSlots.Length;
			}
			return false;
		case ItemType.ActiveSkill:
			if (skillSlot >= 0)
			{
				return skillSlot < mActiveItemSlots.Length;
			}
			return false;
		default:
			return false;
		}
	}

	public void SetupEmptyIconClickHandler(Action<ItemType> handleEditingSkillBtnClick)
	{
		mOnClickEmptyIcon = handleEditingSkillBtnClick;
	}

	private ItemIcon GetItemIcon(ItemType skillType, int skillSlot, PlayerItemDataWrap itemData)
	{
		T[] itemSlots = GetItemSlots(skillType);
		ItemIcon icon = ItemIconManager.GetIcon(itemData, ((Component)itemSlots[skillSlot]).transform);
		mInitItemIcon?.Invoke(icon, skillType, skillSlot);
		return icon;
	}

	protected T[] GetItemSlots(ItemType itemType)
	{
		switch (itemType)
		{
		case ItemType.ActiveSkill:
			return mActiveItemSlots;
		case ItemType.PassiveSkill:
			return mPassiveItemSlots;
		default:
			Debug.LogError((object)$"技能面板无法处理特殊的 ItemType：{itemType}");
			return new T[4];
		}
	}
}

}
