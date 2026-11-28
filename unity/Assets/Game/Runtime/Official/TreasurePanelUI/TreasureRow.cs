// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{
using System.Collections.Generic;

using UnityEngine;
using UnityEngine.UI;

public class TreasureRow : MonoBehaviour, ITreasurePanelActor
{
    private ITreasurePanelServices services;
    private ITreasurePanelServices Services => services ?? throw new System.InvalidOperationException("Bind original treasure panel services before activation.");
    public void Configure(ITreasurePanelServices value) => services = value ?? throw new System.ArgumentNullException(nameof(value));

	[SerializeField]
	private WorldMultiLanguageText mTitle;

	[SerializeField]
	private Transform mItemSlot;

	[SerializeField]
	private GameObject mItemPrefab;

	private TreasureRowData mData;

	private List<ItemIconTreasurePanel> mTreasurePanelItems;

	private void Awake()
	{
		mTreasurePanelItems = new List<ItemIconTreasurePanel>();
	}

	protected void OnEnable()
	{
		Services.OnTreasureAdd += MainPlayer_OnTreasureAdd;
	}

	protected void OnDisable()
	{
		if (Services.Icons.PlayerAvailable)
		{
			Services.OnTreasureAdd -= MainPlayer_OnTreasureAdd;
		}
		HideAllItemIcon();
	}

	protected void OnDestroy()
	{
		mTreasurePanelItems.Clear();
	}

	private void MainPlayer_OnTreasureAdd(IProfessionItemData itemData)
	{
		int num = mTreasurePanelItems.FindIndex((ItemIconTreasurePanel it) => it.myInfo.ClassId == itemData.Info.ClassId);
		if (num >= 0)
		{
			InitTreasureIcon(itemData.Info.ClassId, num);
		}
	}

	public void Init(TreasureRowData data)
	{
		mData = data;
		DoInit();
		LayoutRebuilder.ForceRebuildLayoutImmediate(((Component)this).GetComponent<RectTransform>());
	}

	private void DoInit()
	{
		mTitle.SetKey(mData.TitleKey);
		((Component)mTitle).gameObject.SetActive(!string.IsNullOrEmpty(mData.TitleKey));
		for (int i = 0; i < mData.Treasures.Count; i++)
		{
			int id = mData.Treasures[i];
			InitTreasureIcon(id, i);
		}
		LayoutRebuilder.ForceRebuildLayoutImmediate(((Component)mItemSlot).GetComponent<RectTransform>());
	}

	private ItemIconTreasurePanel InitTreasureIcon(int id, int index)
	{
		IProfessionItemData itemById = Services.Icons.GetItemById(id);
		bool flag = itemById != null;
		ItemIconTreasurePanel itemIcon = GetItemIcon(index);
		itemIcon.Clear();
		((Component)itemIcon).gameObject.SetActive(true);
		itemIcon.SetCenterHint(show: true);
		if (!flag)
		{
			itemIcon.Init(id);
		}
		else
		{
			itemIcon.Init(itemById);
			itemIcon.SetLevel();
		}
		itemIcon.SetShadowImg(show: false);
		itemIcon.ShowStar().SetAttachment(ItemIconAttachmentType.NotGotTip, !flag).SetAttachment(ItemIconAttachmentType.Upgrade, show: false)
			.SetClickListener((ItemIcon itemIcon2) =>
			{
				itemIcon2.PopupInfoDialog((GameObject go) =>
				{
					go.GetComponent<TreasureDetailDialog>().SetCanOperation(canOperation: true);
				});
			});
		itemIcon.UnhasShow(!flag);
		return itemIcon;
	}

	private ItemIconTreasurePanel GetItemIcon(int index)
	{
		if (index >= mTreasurePanelItems.Count)
		{
			ItemIconTreasurePanel component = Services.InstantiateItem(mItemPrefab, mItemSlot).GetComponent<ItemIconTreasurePanel>();
			mTreasurePanelItems.Add(component);
		}
		return mTreasurePanelItems[index];
	}

	private void HideAllItemIcon()
	{
		foreach (ItemIconTreasurePanel mTreasurePanelItem in mTreasurePanelItems)
		{
			((Component)mTreasurePanelItem).gameObject.SetActive(false);
		}
	}
}

}
