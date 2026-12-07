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

public class ComposeTargetPanelListItem : MonoBehaviour, IGameObjectPoolItem
{
    private IItemMergeViewServices services;
    private IItemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original merge UI services before initialization.");
    public void Configure(IItemMergeViewServices value) { services = value ?? throw new ArgumentNullException(nameof(value)); }

	[SerializeField]
	private ItemIcon mItemIcon;

	[SerializeField]
	private Button mButton;

	public Action<ComposeTargetPanelListItem> OnClickAction;

	public ItemInfo ItemInfo { get; private set; }

	public ItemIcon ItemIcon => mItemIcon;

	private void Awake()
	{
		((UnityEvent)mButton.onClick).AddListener((UnityAction)OnClick);
	}

	private void OnDisable()
	{
		RecycleIcon();
		ItemInfo = null;
	}

	public void Init(ItemInfo itemInfo)
	{
		ItemInfo = itemInfo;
		RecycleIcon();
		mItemIcon.Init(itemInfo);
		ItemIcon.Init(itemInfo).SetBottomName();
		UpdateStatus();
	}

	private void UpdateStatus()
	{
		bool show = IsLimit();
		ItemIcon.SetAttachment(ItemIconAttachmentType.Limit, show);
	}

	public void UpdateRedDot()
	{
		bool show = false;
		if (ItemInfo != null && !IsLimit())
		{
			if (!Services.ShowCanMergeRedDot(Services.GetItemType(ItemInfo)))
			{
				return;
			}
			show = Services.Rules.CanMerge(Services.Player, ItemInfo.ClassId, recursion: true);
		}
		mItemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, show);
	}

	public bool IsLimit()
	{
		return Services.IsFunctionLimited(ItemInfo.ClassId);
	}

	public long GetMergeCount()
	{
		return Services.Rules.CalcCanMergeAmout(Services.Player, ItemInfo.ClassId);
	}

	private void RecycleIcon()
	{
		mItemIcon.Clear();
	}

	public void OnGameObjectPoolReset()
	{
		RecycleIcon();
	}

	public void OnGameObjectPoolClear()
	{
		RecycleIcon();
	}

	private void OnClick()
	{
		OnClickAction?.Invoke(this);
	}
}

}
