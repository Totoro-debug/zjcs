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
public class CookingEffectInfoUIBuff : CookingEffectInfoUIBase
{
	[SerializeField]
	protected CookingBuffActivateForStageItem mStageItemTemp;

	[SerializeField]
	protected Transform mStageItemRoot;

	[SerializeField]
	private MultiLanguageText mRoundTitleText;

	[SerializeField]
	private MultiLanguageText mRemainRoundText;

	[SerializeField]
	private PlayerPropItem mRemainRoundItem;

	private CookingExtraInfoBuff mInfo;

	private PlayerCookingDataWrap mData;

	private GameObjectPool<CookingBuffActivateForStageItem> mStageItemPool;

	private List<CookingBuffActivateForStageItem> mStageItems = new List<CookingBuffActivateForStageItem>();

	public override CookingEffectType EffectType => CookingEffectType.Buff;

	public void Init(PlayerCookingDataWrap cookingData, CookingExtraInfoBase info)
	{
		mData = cookingData;
		Init(cookingData.Id, info);
	}

	protected override void Awake()
	{
		base.Awake();
		mStageItemPool = new GameObjectPool<CookingBuffActivateForStageItem>(((Component)this).transform, mStageItemRoot, mStageItemTemp);
	}

	protected override void OnDisableAndInited()
	{
		mData = null;
		base.OnDisableAndInited();
	}

	protected override void InitImp(CookingExtraInfoBase info)
	{
		mInfo = info as CookingExtraInfoBuff;
	}

	protected override void RefreshImp()
	{
		CookingDescriptionStatus statusEffectInfo = Services.Descriptions.Status(mInfo.StatusEffectId);
		mStageItemPool.ReturnMany(mStageItems);
		switch (statusEffectInfo.ActivateModeType)
		{
		case 0:
		{
			CookingBuffActivateForStageItem cookingBuffActivateForStageItem = mStageItemPool.Borrow();
			mStageItems.Add(cookingBuffActivateForStageItem);
			cookingBuffActivateForStageItem.InitForAllScope();
			break;
		}
		case 1:
		{
			List<int> vaildShowScopes = statusEffectInfo.GetVaildShowScopes(Services.Descriptions.ScopeLimited);
			for (int i = 0; i < vaildShowScopes.Count; i++)
			{
				CookingBuffActivateForStageItem cookingBuffActivateForStageItem = mStageItemPool.Borrow();
				mStageItems.Add(cookingBuffActivateForStageItem);
				cookingBuffActivateForStageItem.InitWithScope(vaildShowScopes[i]);
			}
			break;
		}
		}
		foreach (int fightStatusId in statusEffectInfo.FightStatusIds)
		{
			
			foreach (KeyValuePair<int, long> item in Services.Descriptions.SkillProperties(fightStatusId))
			{
				PlayerPropItem playerPropItem = Borrow();
				PropType key = (PropType)item.Key;
				string text = Services.Text(Services.PropertyNameKey((int)key));
				string value = Services.PropertyValue((int)key, item.Value, null);
				playerPropItem.Init(text, value);
			}
		}
		if (mData == null)
		{
			mRoundTitleText.SetKey(statusEffectInfo.IsReduceOncePerPlay ? "ui_cooking_buff_total_times_playmode" : "ui_cooking_buff_total_times");
			UpdateRemainCount(statusEffectInfo.MaxActivateTimes);
		}
		else
		{
			mRoundTitleText.SetKey(statusEffectInfo.IsReduceOncePerPlay ? "ui_cooking_buff_remain_times1_playmode" : "ui_cooking_buff_remain_times1");
			int count = Services.DisplayRemainTimes(statusEffectInfo.ClassId);
			UpdateRemainCount(count);
		}
		for (int j = 0; j < mEffectItems.Count; j++)
		{
			mEffectItems[j].SetBgVisible(j % 2 == 0);
		}
		mRemainRoundItem.SetBgVisible(mEffectItems.Count % 2 == 0);
	}

	private void UpdateRemainCount(int count)
	{
		if (count < 0)
		{
			mRemainRoundText.SetKey("ui_cooking_prop_effect_permanent_time");
			return;
		}
		mRemainRoundText.SetKey("{0}", count);
	}
}
}
