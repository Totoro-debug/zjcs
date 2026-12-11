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

public class DecomposePreviewContentSimpleController : MonoBehaviour, IDecomposePreviewContentController
{
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private DecomposePreviewItem mPrefab;

	[SerializeField]
	private Transform mSlot;

	[SerializeField]
	private int mHandleCellLimit = 3;

	private List<DecomposePreviewItem> mItems = new List<DecomposePreviewItem>();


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
		if (itemToAmount.Count > mHandleCellLimit)
		{
			return false;
		}
		foreach (DecomposePreviewItem mItem in mItems)
		{
			((Component)mItem).gameObject.SetActive(false);
		}
		int num = 0;
		foreach (KeyValuePair<DecomposePreviewContent.SortKey, long> item in itemToAmount)
		{
			DecomposePreviewItem decomposePreviewItem = AddItem(num, item.Key.ClassId);
			decomposePreviewItem.SetSplit(num > 0);
			num++;
			((Component)decomposePreviewItem).gameObject.SetActive(true);
			decomposePreviewItem.SetAmount(item.Value);
		}
		return true;
	}

	public DecomposePreviewItem AddItem(int index, int itemClassId)
	{
		if (index >= mItems.Count)
		{
			mItems.Add(Services.InstantiateUi(mPrefab.gameObject, mSlot, false).GetComponent<DecomposePreviewItem>());
		}
		DecomposePreviewItem decomposePreviewItem = mItems[index];
		decomposePreviewItem.SetIcon(itemClassId);
		return decomposePreviewItem;
	}
}
}
