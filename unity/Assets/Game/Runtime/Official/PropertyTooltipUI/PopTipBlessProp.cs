// Original property tooltip controllers; explicit scene input, resource and window boundaries.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Rank = System.Int32;
namespace Zjcs.Official.PropertyTooltipUI {

public class PopTipBlessProp : MonoBehaviour
{
    public IPropertyTooltipServices Services { get; set; }
	[SerializeField]
	private PopTipNormal mPopWindow;

	[SerializeField]
	private RankIsMatchDesc mRankIsMatchDesc;

	[SerializeField]
	private MultiLanguageText mDescText;

	public const string kNormalWithBlessKey = "ui_equip_attribuate_kNormalWithBlessKey";

	public const string kUnEffectKey = "ui_equip_attribuate_kUnEffectKey";

	public const string kUnEffectAllKey = "ui_equip_attribuate_kUnEffectAllKey";

	public void Init(Rank itemRank, string desc, bool isEffect, string unEffectKey = "ui_bless_prop_not_effect", string unSeasonMatch = "ui_daily_equip_suit_extra_rank_desc")
	{
		mPopWindow.Init(Services.PointerPosition);
		mDescText.SetKey("{0}", desc);
		mRankIsMatchDesc.ShowTip(isEffect, itemRank, unEffectKey, unSeasonMatch);
	}

	public static string GetBlessDesc(string rawValueDesc, string blessValueDesc, bool hasBless = false, bool isEffect = true)
	{
		if (hasBless)
		{
			if (isEffect)
			{
				return LanguageManager.Instance.GetTextFormated("ui_equip_attribuate_kNormalWithBlessKey", rawValueDesc, blessValueDesc);
			}
			return LanguageManager.Instance.GetTextFormated("ui_equip_attribuate_kUnEffectKey", rawValueDesc, blessValueDesc);
		}
		return LanguageManager.Instance.GetTextFormated("{0}", rawValueDesc);
	}

	public static string GetMutilBlessDesc(List<IPropertyTooltipHyperlinkParameter> hyperLinkBlessPropParams, bool isGray, bool isMutex)
	{
		string text = "";
		for (int i = 0; i < hyperLinkBlessPropParams.Count; i++)
		{
			if (hyperLinkBlessPropParams[i] is IPropertyTooltipBlessParameter hyperLinkBlessPropParam && (isMutex || !hyperLinkBlessPropParam.BlessValueIsNone))
			{
				text += hyperLinkBlessPropParam.PropDesc;
				if (i != hyperLinkBlessPropParams.Count - 1)
				{
					text += LanguageManager.Instance.GetText("common_delimiter");
				}
			}
		}
		if (isGray)
		{
			return LanguageManager.Instance.GetTextFormated("ui_equip_attribuate_kUnEffectAllKey", text);
		}
		return text;
	}
}

}
