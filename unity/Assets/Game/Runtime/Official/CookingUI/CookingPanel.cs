// Complete original cooking controller; application owners explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.EquipmentUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.CookingUI {

public class CookingPanel : UIBase, LoopScrollDataSource
{
    private ICookingViewServices services;
    private ICookingViewServices Services => services ?? throw new InvalidOperationException("Bind original cooking owners before initialization.");
    public void Configure(ICookingViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original cooking controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public ItemIcon ItemIcon;

	public List<ItemIcon> MaterialsList;

	public WorldStateSwitcher<int> StateSwitcher;

	public SetCountSlider SetCountSlider;

	public Button Btn;

	public LoopVerticalScrollRect ScrollRect;

	public MultiLanguageText ItemDesc;

	public GameObject BtnRedDot;

	private Transform mDefaultRecoveryItem;

	private int mSelectedId;

	private List<CookingInfo> mItemInfoList = new List<CookingInfo>();

	private List<PlayerItemDataWrap> mFormulaList = new List<PlayerItemDataWrap>();

	private CookingInfo mCfg;

	private bool mCanMake;
	private ICookingNewMarkManager CookingNewMarkManager => Services.NewMarks;


	public Transform DefaultRecoveryItem => mDefaultRecoveryItem;

	public int SelectedId
	{
		get
		{
			return mSelectedId;
		}
		set
		{
			if (mSelectedId != value)
			{
				mSelectedId = value;
				RefreshView();
				ScrollRect.RefreshCells();
			}
		}
	}

	public bool IsSelect => mSelectedId > 0;

	private void Awake()
	{
		((UnityEvent)Btn.onClick).AddListener((UnityAction)OnBtnClick);
		SetCountSlider.OnCurrentCountUpdate += SetCountSlider_OnCurrentCountUpdate;
		ScrollRect.dataSource = this;
	}

	private void SetCountSlider_OnCurrentCountUpdate(long obj)
	{
		RefreshMaterials();
	}

	protected override void Start()
	{
		InitWrapper(null);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		Services.RegisterRewardHandler(HandleReward);
		ResetView();
		RefreshView();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.AwardManagerAvailable)
		{
			Services.RemoveRewardHandler(HandleReward);
		}
		if (Services.PlayerAvailable)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		ScrollRect.ClearCells();
		base.OnDisableAndInited();
	}

	protected override void OnDisable()
	{
		if (CookingNewMarkManager != null)
		{
			foreach (CookingInfo mItemInfo in mItemInfoList)
			{
				CookingNewMarkManager.RemoveNewMark(mItemInfo.Id);
			}
		}
		base.OnDisable();
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, object sourceData)
	{
		RefreshView();
		RefreshContent();
	}

	private void ResetView()
	{
		mSelectedId = 0;
		mDefaultRecoveryItem = null;
		RefreshContent();
	}

	public void RefreshContent()
	{
		IReadOnlyCollection<PlayerItemDataWrap> readOnlyCollection = Services.Player.FindItemsByItemType(ItemType.CookingFormula);
		CookingInfoParser cookingInfoParser = Services.Catalog;
		mFormulaList.Clear();
		foreach (PlayerItemDataWrap formula in readOnlyCollection)
		{
			if (cookingInfoParser.Formula2CookingLookup.TryGetValue(formula.Id, out var value) && cookingInfoParser.Get(value).IsLimit(Services.Player) && mFormulaList.Find((PlayerItemDataWrap item) => item.Id == formula.Id) == null)
			{
				mFormulaList.Add(formula);
			}
		}
		mFormulaList.Sort(Services.CompareFormulaItems);
		Services.Catalog.GetUnlockedCooking(Services.Player, ref mItemInfoList);
		CookingMakeItemComparer itemComparer = new CookingMakeItemComparer(Services);
		mItemInfoList.Sort((CookingInfo x, CookingInfo y) =>
		{
			ItemInfo x2 = Services.GetItem(x.Id);
			ItemInfo y2 = Services.GetItem(y.Id);
			return itemComparer.DefaultComparer(x2, y2);
		});
		ScrollRect.totalCount = mFormulaList.Count + mItemInfoList.Count;
		ScrollRect.RefillCells();
	}

	private void RefreshView()
	{
		if (!IsSelect)
		{
			StateSwitcher.SetState(0);
		}
		else if (Services.Catalog.TryGet(mSelectedId, out mCfg))
		{
			RefreshMaterials();
			long num = mCfg.CalcCanMakeCount(Services.Player);
			num = (long)Mathf.Clamp((float)num, 0f, (float)Services.MaxCookingCountAtATime);
			mCanMake = num > 0;
			SetCountSlider.Init(1L, num, 1L, 1L);
			BtnRedDot.SetActive(IsShowRedDot(mSelectedId));
		}
	}

	private void RefreshMaterials()
	{
		long count = SetCountSlider.CurrentCount * mCfg.Count;
		ItemIcon.Init(mSelectedId).SetCount(count).SetBottomName()
			.SetClickPopupInfoDialog();
		Services.SetDescription(ItemDesc, mSelectedId);
		int count2 = mCfg.Materials.Count;
		if (MaterialsList.Count < count2)
		{
			Debug.LogError("CookingPanel: MaterialsListCount:" + MaterialsList.Count + " < cfg.MaterialsCount:" + count2);
			return;
		}
		StateSwitcher.SetState(count2);
		int num = 0;
		foreach (KeyValuePair<int, long> material in mCfg.Materials)
		{
			ItemIcon itemIcon = MaterialsList[num++];
			long num2 = (long)Mathf.Max(1f, (float)SetCountSlider.CurrentCount);
			long num3 = material.Value * num2;
			long itemAmount = Services.Player.GetItemAmount(material.Key);
			string text = Services.Compact(itemAmount).ToString();
			bool flag = itemAmount < num3;
			if (flag)
			{
				text = Services.Icons.DecorateLack(text).ToString();
			}
			ProfessionItemText bottomText = new ProfessionItemText { Key = "{0}/{1}", Args = new object[] { text, Services.Compact(num3) } };
			bool show = flag && Services.CanGet(material.Key, Services.Player);
			itemIcon.Init(material.Key).SetClickPopupInfoDialog().SetBottomText(bottomText)
				.SetCenterHint(show, "ui_ItemIcon_centerHint_canGet");
		}
	}

	private bool HandleReward(object msg)
    {
        if (!Services.IsCookingReward(msg)) return false;
        Services.ShowAward(msg, "ui_cooking_make_success");
        return true;
    }

	private void OnBtnClick()
	{
		if (!mCanMake)
		{
			Services.Broadcast("ui_cooking_make_item_not_enough");
			return;
		}
		Services.Cook(mSelectedId, SetCountSlider.CurrentCount, RefreshContent);
	}

	public void ProvideData(Transform transform, int idx)
	{
		CookingPanelItem component = ((Component)transform).GetComponent<CookingPanelItem>();
		int num = ((idx < mFormulaList.Count) ? mFormulaList[idx].Id : mItemInfoList[idx - mFormulaList.Count].Id);
		component.Init(num, OnItemClick, IsSelected, ItemIconShow);
		if (num == Services.Catalog.GetBestUnlockedRecoveryCookingId(Services.Player))
		{
			mDefaultRecoveryItem = transform;
		}
	}

	private void OnItemClick(int id)
	{
		ItemInfo itemInfo = Services.GetItem(id);
		if (Services.GetItemType(itemInfo) == ItemType.CookingFormula)
		{
			Services.PopupFormula(itemInfo, this, 0L, PopupItemDetailDialogCallBack);
			return;
		}
		CookingNewMarkManager.RemoveNewMark(id);
		SelectedId = id;
	}

	private bool IsSelected(int id)
	{
		return SelectedId == id;
	}

	private bool IsShowRedDot(int id)
	{
		if (Services.Catalog.Get(id).Type != 0)
		{
			return false;
		}
		Player mainPlayer = Services.Player;
		CookingInfoParser cookingInfoParser = Services.Catalog;
		int bestUnlockedRecoveryCookingId = cookingInfoParser.GetBestUnlockedRecoveryCookingId(mainPlayer);
		if (id != bestUnlockedRecoveryCookingId)
		{
			return false;
		}
		if (!cookingInfoParser.Get(id).CanMake(mainPlayer))
		{
			return false;
		}
		return mainPlayer.GetItemAmount(id) < Services.CookingRecoveryCountThreshold;
	}

	private void ItemIconShow(int id, ItemIcon itemIcon)
	{
		ItemInfo itemInfo = Services.GetItem(id);
		if (Services.GetItemType(itemInfo) == ItemType.CookingFormula)
		{
			itemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, show: true);
			itemIcon.SetAttachment(ItemIconAttachmentType.Learnable, show: true);
			return;
		}
		bool flag = IsShowRedDot(id);
		itemIcon.SetAttachment(ItemIconAttachmentType.RedDotTip, flag);
		itemIcon.SetAttachment(ItemIconAttachmentType.Mask, !Services.GetRecipePart(itemInfo).CanMake(Services.Player));
		itemIcon.SetAttachment(ItemIconAttachmentType.NewTip, !flag && CookingNewMarkManager.IsNew(id));
	}

	private void PopupItemDetailDialogCallBack(GameObject go)
	{
		Services.ShowFormulaUse(go, true);
	}
}

}
