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

public class DecomposePreviewContentScrollRectController : MonoBehaviour, IDecomposePreviewContentController, LoopScrollDataSource
{
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private LoopHorizontalScrollRect mScrollRect;

	private SortedList<DecomposePreviewContent.SortKey, long> mItemToAmount = new SortedList<DecomposePreviewContent.SortKey, long>();

	private void OnDisable()
	{
		mScrollRect.ClearCells();
		mItemToAmount = null;
	}

	public bool TryHandleItems(SortedList<DecomposePreviewContent.SortKey, long> itemToAmount)
	{
		if (itemToAmount == null)
		{
			return false;
		}
		if (itemToAmount.Count <= 0)
		{
			return false;
		}
		mItemToAmount = itemToAmount;
		mScrollRect.dataSource = this;
		mScrollRect.totalCount = mItemToAmount.Count;
		mScrollRect.RefillCells();
		return true;
	}

	public void ProvideData(Transform transform, int idx)
	{
		DecomposePreviewItem decomposePreviewItem = default;
		if (((Component)transform).TryGetComponent<DecomposePreviewItem>(out decomposePreviewItem))
		{
			DecomposePreviewContent.SortKey key = mItemToAmount.Keys[idx];
			decomposePreviewItem.SetIcon(key.ClassId);
			decomposePreviewItem.SetAmount(mItemToAmount[key]);
			decomposePreviewItem.SetSplit(idx > 0);
		}
	}
}
}
