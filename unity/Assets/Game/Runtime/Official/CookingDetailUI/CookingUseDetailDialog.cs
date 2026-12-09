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
public class CookingUseDetailDialog : UIBase, IItemDetailDialog
{
    private ICookingDetailServices services;
    private ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public ItemDetailDialog ItemDetailDialog;

	public ItemDetailDialogUseContent UseItemContent;

	[SerializeField]
	private CookingEffectInfoContentUI mEffectContentUI;

	public void Init(int itemId, long requireCount = 0L)
	{
		ItemDetailDialog.Init(itemId, requireCount);
		UseItemContent.Init(itemId);
		Refresh();
	}

	public void Init(PlayerItemDataWrap itemData, long requireCount = 0L)
	{
		ItemDetailDialog.Init(itemData, requireCount);
		UseItemContent.Init(itemData.Id);
		Refresh();
	}

	private void Refresh()
	{
		UpdateFuncDesc();
		mEffectContentUI.Init(ItemDetailDialog.ItemInfo.ClassId);
	}

	private void UpdateFuncDesc()
	{
		Services.SetFunctionDescription(ItemDetailDialog.FuncDescText, ItemDetailDialog.ItemInfo.ClassId, Services.VisibleScopesName(ItemDetailDialog.ItemInfo.ClassId));
	}
}
}
