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
public class CookingEffectInfoUIRecovery : CookingEffectInfoUIBase
{
	private CookingExtraInfoRecovery mInfo;

	public override CookingEffectType EffectType => CookingEffectType.Recovery;

	protected override void InitImp(CookingExtraInfoBase info)
	{
		mInfo = info as CookingExtraInfoRecovery;
	}

	protected override void RefreshImp()
	{
		PlayerPropItem playerPropItem = Borrow();
		string text = ((mInfo.CureValue > 0.0) ? Services.Compact((long)mInfo.CureValue).ToString() : string.Empty);
		string value;
		if (mInfo.CurePercent <= 0f)
		{
			value = text;
		}
		else
		{
			value = ((!(mInfo.CureValue > 0.0)) ? Services.PercentText(mInfo.CurePercent) : Services.Format("ui_common_prop_and_percent1", Services.PercentText(mInfo.CurePercent), text));
		}
		string propTypeNameKey = Services.PropertyNameKey((int)PropType.MaxHp);
		playerPropItem.Init(propTypeNameKey, value);
		playerPropItem.SetBgVisible(visible: true);
	}
}
}
