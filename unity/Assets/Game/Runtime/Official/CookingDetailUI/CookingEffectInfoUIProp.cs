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
public class CookingEffectInfoUIProp : CookingEffectInfoUIBase
{
	[SerializeField]
	private Button mEffectFullBtn;

	private CookingExtraInfoProp mInfo;

	private Dictionary<PropType, long> mPropValueDict = new Dictionary<PropType, long>();
	

	public override CookingEffectType EffectType => CookingEffectType.Prop;

	protected override void Awake()
	{
		base.Awake();
		((UnityEvent)mEffectFullBtn.onClick).AddListener((UnityAction)OnEffectFullBtnClick);
	}

	protected override void InitImp(CookingExtraInfoBase info)
	{
		mInfo = info as CookingExtraInfoProp;
	}

	protected override void RefreshImp()
	{
		mPropValueDict.Clear();
		CookingInfo info = Services.GetRecipe(mId);
		Services.CalculateCookingPropValue(info.Id, 1L, ref mPropValueDict);
		CookingPropEffectFullInfo cookingPropEffectFullInfo = null;
		if (Services.TryGetCookingData(mId, out var obj))
		{
			long count = obj.UseTimes + 1;
			if (Services.TryGetTierInRange(obj.Id, count, out var info2) && !(OfficialCookingEffects.Int2Float(info2.Efficiency) >= 1f))
			{
				cookingPropEffectFullInfo = info2;
			}
		}
		bool flag = cookingPropEffectFullInfo != null;
		Color? val = (flag ? new Color?(Services.Red) : ((Color?)null));
		for (int i = 0; i < mInfo.PropTypes.Count; i++)
		{
			PlayerPropItem playerPropItem = Borrow();
			PropType propType = mInfo.PropTypes[i];
			string propTypeNameKey = Services.PropertyNameKey((int)propType);
			long val2 = (flag ? ((long)((float)mPropValueDict[propType] * OfficialCookingEffects.Int2Float(cookingPropEffectFullInfo.Efficiency))) : mPropValueDict[propType]);
			string value = Services.PropertyValue((int)propType, val2, val);
			playerPropItem.Init(propTypeNameKey, value);
			playerPropItem.SetBgVisible(visible: true);
		}
	}

	private void OnEffectFullBtnClick() { Services.PopupFullEffect(this, mId); }
}
}
