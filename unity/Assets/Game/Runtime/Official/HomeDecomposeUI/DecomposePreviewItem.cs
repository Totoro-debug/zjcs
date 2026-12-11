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

public class DecomposePreviewItem : MonoBehaviour
{
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private Image mIcon;

	[SerializeField]
	private MultiLanguageText mAmountTxt;

	[SerializeField]
	private WorldStateSwitcher<bool> mSplitSwitcher;

	private int mItemClassId = -1;

	private long mAmount;

	private ProfessionResourceOperationBag mBag;
	public IProfessionImageResourceLoader ResourceLoader { get; set; }

	private void OnEnable()
	{
		mBag = new ProfessionResourceOperationBag();
		Refresh();
	}

	private void OnDisable()
	{
		mBag?.Dispose();
	}

	public void SetSplit(bool isSplit)
	{
		mSplitSwitcher.SetState(isSplit);
	}

	public void SetIcon(int itemClassId)
	{
		mItemClassId = itemClassId;
	}

	public void SetAmount(long amount)
	{
		mAmount = amount;
		Refresh();
	}

	private void Refresh()
	{
		if (((Component)this).gameObject.activeInHierarchy)
		{
			ItemInfo itemInfo = Services.GetItemInfo(mItemClassId);
			if (itemInfo != null)
			{
				var assetOperationHandle = mBag.Add(ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + itemInfo.Icon));
				mIcon.sprite = assetOperationHandle.Result;
				mAmountTxt.Format(mAmount);
			}
		}
	}
}
}
