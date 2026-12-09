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
public abstract class CookingEffectInfoUIBase : UIBase, IGameObjectPoolItem
{
    private ICookingDetailServices services;
    protected ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	[SerializeField]
	protected PlayerPropItem mEffectItemTemp;

	[SerializeField]
	protected Transform mEffectItemRoot;

	[SerializeField]
	protected MultiLanguageText mTitleTxt;

	protected GameObjectPool<PlayerPropItem> mEffectItemPool;

	protected List<PlayerPropItem> mEffectItems = new List<PlayerPropItem>();

	protected int mId;

	public abstract CookingEffectType EffectType { get; }

	public void Init(int id, CookingExtraInfoBase info)
	{
		InitWrapper(() =>
		{
			mId = id;
			InitImp(info);
		});
	}

	protected abstract void InitImp(CookingExtraInfoBase info);

	protected virtual void Awake()
	{
		mEffectItemPool = new GameObjectPool<PlayerPropItem>(((Component)this).transform, mEffectItemRoot, mEffectItemTemp);
	}

	protected override void OnEnableAndInited()
	{
		Refresh();
	}

	private void Refresh()
	{
		mTitleTxt.SetKey(Services.EffectTitleKey(EffectType));
		mEffectItemPool.ReturnMany(mEffectItems);
		RefreshImp();
	}

	protected abstract void RefreshImp();

	protected PlayerPropItem Borrow()
	{
		PlayerPropItem playerPropItem = mEffectItemPool.Borrow();
		mEffectItems.Add(playerPropItem);
		return playerPropItem;
	}

	public void OnGameObjectPoolReset()
	{
	}

	public void OnGameObjectPoolClear()
	{
	}
}
}
