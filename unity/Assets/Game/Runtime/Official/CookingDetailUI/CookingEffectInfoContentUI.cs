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
public class CookingEffectInfoContentUI : UIBase
{
    private ICookingDetailServices services;
    private ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	private MonoDictionary<CookingEffectType, CookingEffectInfoUIBase> mEffectItemConfig;

	[SerializeField]
	private Transform mEffectItemContent;

	private GameObjectTypeSetPools<CookingEffectType, CookingEffectInfoUIBase> mEffectItemTypePool;

	private List<CookingEffectInfoUIBase> mEffectItems = new List<CookingEffectInfoUIBase>();

	private int mId;

	public void Init(int cookingId)
	{
		InitWrapper(() =>
		{
			mId = cookingId;
		});
	}

	private void Awake()
	{
		mEffectItemTypePool = new GameObjectTypeSetPools<CookingEffectType, CookingEffectInfoUIBase>(((Component)this).transform, CreateItem);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.CookingDataUpdated += OnCookingDataUpdate;
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.PlayerAvailable)
		{
			Services.CookingDataUpdated -= OnCookingDataUpdate;
		}
		base.OnDisableAndInited();
	}

	private void OnCookingDataUpdate(PlayerCookingDataWrap data)
	{
		Refresh();
	}

	private void Refresh()
	{
		foreach (CookingEffectInfoUIBase mEffectItem in mEffectItems)
		{
			mEffectItemTypePool.GetPoolByType(mEffectItem.EffectType).Return(mEffectItem);
		}
		mEffectItems.Clear();
		foreach (KeyValuePair<CookingEffectType, CookingExtraInfoBase> effectInfo in Services.GetRecipe(mId).EffectInfos)
		{
			CookingEffectInfoUIBase cookingEffectInfoUIBase = mEffectItemTypePool.GetPoolByType(effectInfo.Key).Borrow(mEffectItemContent);
			cookingEffectInfoUIBase.Init(mId, effectInfo.Value);
			mEffectItems.Add(cookingEffectInfoUIBase);
		}
	}

	private GameObject CreateItem(CookingEffectType type)
	{
		if (!mEffectItemConfig.TryGetValue(type, out var value))
		{
			Debug.LogError("CookingEffectInfoContentUI not support type:" + type);
			return null;
		}
		return ((Component)value).gameObject;
	}
}
}
