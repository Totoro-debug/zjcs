// Original cooking detail controller. Scene, parser and role owners are explicit.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.Cooking;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using PlayerPropItem = Zjcs.Official.ProfessionUI.ProfessionPlayerPropItem;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using CookingExtraInfoBase = Zjcs.Official.CookingDetailUI.CookingDetailEffect;
using CookingExtraInfoRecovery = Zjcs.Official.CookingDetailUI.CookingDetailRecovery;
using CookingExtraInfoBuff = Zjcs.Official.CookingDetailUI.CookingDetailBuff;
using CookingExtraInfoProp = Zjcs.Official.CookingDetailUI.CookingDetailProp;
using PlayerCookingDataWrap = Zjcs.Official.CookingDetailUI.CookingDetailPlayerData;
using CookingPropEffectFullInfo = Zjcs.Official.Cooking.CookingEffectTier;
using CookingInfo = Zjcs.Official.CookingDetailUI.CookingDetailRecipe;
using PropType = Zjcs.Official.ProfessionUI.ProfessionPropertyType;
namespace Zjcs.Official.CookingDetailUI {
public class CookingFormulaUseDetailDialog : UIBase, IItemDetailDialog
{
    private ICookingDetailServices services;
    private ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public enum CookingFormulaUseStateType
	{
		Lock,
		LockAndAuctionable,
		Unlock,
		UnlockAndAuctionable,
		UnlockAndSplit,
		UnlockAndSplitAndAuctionable
	}

	public ItemDetailDialog ItemDetailDialog;

	public ItemDetailDialogUseContent UseItemContent;

	[SerializeField]
	private CookingEffectInfoContentUI mEffectContentUI;

	[SerializeField]
	private Transform mMaterialsContent;

	[SerializeField]
	private WorldStateSwitcher<CookingFormulaUseStateType> mUseStateSwitcher;

	[SerializeField]
	private Button mTradingPostBtn;

	[SerializeField]
	private Button mDecomposeBtn;

	private int mCookingId;

	private List<ItemIcon> mMaterialItems = new List<ItemIcon>();
	private IProfessionMaterialServices ItemIconManager => Services.Icons;

	public void Init(int itemId, long requireCount = 0L)
	{
		InitWrapper(() =>
		{
			ItemDetailDialog.Init(itemId, requireCount);
			UseItemContent.Init(itemId);
		});
	}

	public void Init(PlayerItemDataWrap itemData, long requireCount = 0L)
	{
		InitWrapper(() =>
		{
			ItemDetailDialog.Init(itemData, requireCount);
			UseItemContent.Init(itemData.Id);
		});
	}

	private void Awake()
	{
		((UnityEvent)mTradingPostBtn.onClick).AddListener((UnityAction)OnTradingPostClick);
		((UnityEvent)mDecomposeBtn.onClick).AddListener((UnityAction)OnDecomposeClick);
	}

	protected override void OnDestroy()
	{
		((UnityEvent)mTradingPostBtn.onClick).RemoveListener((UnityAction)OnTradingPostClick);
		((UnityEvent)mDecomposeBtn.onClick).RemoveListener((UnityAction)OnDecomposeClick);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.PlayerAvailable)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.OnDisableAndInited();
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, object sourceData)
	{
		RefreshState();
	}

	private void Refresh()
	{
		Services.Catalog.Formula2CookingLookup.TryGetValue(ItemDetailDialog.ItemInfo.ClassId, out mCookingId);
		mEffectContentUI.Init(mCookingId);
		RefreshMaterial();
		RefreshState();
	}

	private void RefreshMaterial()
	{
		foreach (ItemIcon mMaterialItem in mMaterialItems)
		{
			ItemIconManager.RecycleIcon(mMaterialItem);
		}
		mMaterialItems.Clear();
		_ = Services.Catalog;
		foreach (KeyValuePair<int, long> material in Services.GetRecipe(mCookingId).Materials)
		{
			ItemIcon icon = ItemIconManager.GetIcon(material.Key, mMaterialsContent);
			mMaterialItems.Add(icon);
			icon.SetCount(material.Value);
			icon.SetClickPopupInfoDialog();
		}
	}

	private void RefreshState()
	{
		bool flag = !Services.Catalog.Get(mCookingId).IsLimit(Services.Player);
		bool flag2 = Services.IsAuctionable(ItemDetailDialog.ItemInfo.ClassId);
		bool flag3 = Services.CanSplit(ItemDetailDialog.ItemInfo.ClassId);
		if (!flag)
		{
			if (flag2)
			{
				mUseStateSwitcher.SetState(CookingFormulaUseStateType.LockAndAuctionable);
			}
			else
			{
				mUseStateSwitcher.SetState(CookingFormulaUseStateType.Lock);
			}
		}
		else if (flag2)
		{
			if (flag3)
			{
				mUseStateSwitcher.SetState(CookingFormulaUseStateType.UnlockAndSplitAndAuctionable);
			}
			else
			{
				mUseStateSwitcher.SetState(CookingFormulaUseStateType.UnlockAndAuctionable);
			}
		}
		else if (flag3)
		{
			mUseStateSwitcher.SetState(CookingFormulaUseStateType.UnlockAndSplit);
		}
		else
		{
			mUseStateSwitcher.SetState(CookingFormulaUseStateType.Unlock);
		}
	}

	private void OnTradingPostClick()
    {
        if (Services.TradeLimited || Services.TradingInteractionLimited) Services.Broadcast(Services.TradeLimitText);
        else Services.PopupAuctionSell();
    }

	private void OnDecomposeClick()
    {
        Services.PopupSplit(ItemDetailDialog.ItemData, () => Services.Close(gameObject));
    }
}
}
