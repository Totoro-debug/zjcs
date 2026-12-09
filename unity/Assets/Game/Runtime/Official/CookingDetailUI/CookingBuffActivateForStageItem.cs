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
public class CookingBuffActivateForStageItem : UIBase, IGameObjectPoolItem
{
    private ICookingDetailServices services;
    private ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	protected MultiLanguageText mStageTxt;

	[SerializeField]
	protected Button mBtn;

	private bool mActivateForAllScope;

	private int mScopeId;

	private int mEntryId;

	public void InitForAllScope()
	{
		InitWrapper(() =>
		{
			mActivateForAllScope = true;
		});
	}

	public void InitWithScope(int scope)
	{
		InitWrapper(() =>
		{
			mScopeId = scope;
			mActivateForAllScope = false;
		});
	}

	private void Awake()
	{
		((UnityEvent)mBtn.onClick).AddListener((UnityAction)OnBtnClick);
	}

	protected override void OnEnableAndInited()
	{
		Refresh();
	}

	private void Refresh()
	{
		if (mActivateForAllScope)
		{
			mStageTxt.SetKey("ui_status_effect_scope_all");
			mEntryId = Services.CookingBuffCommonEntryId;
		}
		else
		{
			mStageTxt.SetKey(Services.ScopeNameKey(mScopeId));
			mEntryId = Services.ScopeEntryId(mScopeId);
		}
	}

	private void OnBtnClick() { Services.ValidateEntry(mEntryId); Services.PopupEntry(mEntryId); }

	public void OnGameObjectPoolReset()
	{
	}

	public void OnGameObjectPoolClear()
	{
	}
}
}
