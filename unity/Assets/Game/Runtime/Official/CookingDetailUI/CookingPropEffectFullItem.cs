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
public class CookingPropEffectFullItem : UIBase, IGameObjectPoolItem
{
    private ICookingDetailServices services;
    private ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public enum DisplayType
	{
		Active,
		Dark,
		Light
	}

	[SerializeField]
	private MultiLanguageText mRangeTxt;

	[SerializeField]
	private MultiLanguageText mEfficiencyTxt;

	[SerializeField]
	private WorldStateSwitcher<DisplayType> mStateSwitcher;

	public CookingPropEffectFullInfo Info { get; private set; }

	public void Init(CookingPropEffectFullInfo info)
	{
		InitWrapper(() =>
		{
			Info = info;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Refresh();
	}

	private void Refresh()
	{
		if (Info.HasEnd)
		{
			mRangeTxt.SetKey("ui_cooking_prop_effect_range1", Info.StartCount, Info.EndCount);
		}
		else
		{
			mRangeTxt.SetKey("ui_cooking_prop_effect_range2", Info.StartCount);
		}
		mEfficiencyTxt.SetKey("{0}", Services.PercentText(Info.Efficiency));
	}

	public void SetDisplayType(DisplayType type)
	{
		mStateSwitcher.SetState(type);
	}

	public void OnGameObjectPoolReset()
	{
	}

	public void OnGameObjectPoolClear()
	{
	}
}
}
