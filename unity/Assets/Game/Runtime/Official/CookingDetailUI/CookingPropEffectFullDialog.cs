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
public class CookingPropEffectFullDialog : UIBase
{
    private ICookingDetailServices services;
    private ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private RuleDialog mRuleDialog;

	[SerializeField]
	private Transform mFullInfoContent;

	[SerializeField]
	private CookingPropEffectFullItem mFullInfoItem;

	[SerializeField]
	private int mTipInfoIndex = 2;

	private int mCookingId;

	private GameObjectPool<CookingPropEffectFullItem> mItemPool;

	private List<CookingPropEffectFullItem> mFullItems;

	private void Awake()
	{
		mItemPool = new GameObjectPool<CookingPropEffectFullItem>(((Component)this).transform, mFullInfoContent, mFullInfoItem);
		mFullItems = new List<CookingPropEffectFullItem>();
	}

	public void Init(int cookingId)
	{
		InitWrapper(() =>
		{
			mCookingId = cookingId;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Refresh();
	}

	private void Refresh()
	{
		if (!Services.TryGetTiers(mCookingId, out var infos))
		{
			Debug.LogError("CookingPropEffectFullDialog: Cant find cfg of cooking:" + mCookingId);
			return;
		}
		mItemPool.ReturnMany(mFullItems);
		foreach (CookingPropEffectFullInfo item in infos)
		{
			CookingPropEffectFullItem cookingPropEffectFullItem = mItemPool.Borrow();
			mFullItems.Add(cookingPropEffectFullItem);
			cookingPropEffectFullItem.Init(item);
		}
		BindRules();
		mRuleDialog.SetRuleWithShowDelegate("CookingPropEffectFullRule", ShowRuleDelegate);
		long num = 1L;
		if (Services.TryGetCookingData(mCookingId, out var obj))
		{
			num += obj.UseTimes;
		}
		for (int i = 0; i < mFullItems.Count; i++)
		{
			CookingPropEffectFullItem cookingPropEffectFullItem2 = mFullItems[i];
			CookingPropEffectFullItem.DisplayType displayType = ((!cookingPropEffectFullItem2.Info.InRange(num)) ? ((i % 2 != 0) ? CookingPropEffectFullItem.DisplayType.Dark : CookingPropEffectFullItem.DisplayType.Light) : CookingPropEffectFullItem.DisplayType.Active);
			cookingPropEffectFullItem2.SetDisplayType(displayType);
		}
	}

    private void BindRules() => mRuleDialog.Rules = Services.RuleTips;
	private void ShowRuleDelegate(TipInfo tipInfo, string key, int index)
	{
		if (index != mTipInfoIndex)
		{
			tipInfo.SetKey(key);
			return;
		}
		long num = 0L;
		if (Services.TryGetCookingData(mCookingId, out var obj))
		{
			num = obj.UseTimes;
		}
		tipInfo.SetKey(key, num);
	}
}
}
