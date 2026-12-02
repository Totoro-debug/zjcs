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

public class RankIsMatchDesc : MonoBehaviour
{
    public IPropertyTooltipServices Services { get; set; }
	[SerializeField]
	private MultiLanguageText mRankMatchText;

	[SerializeField]
	private WorldStateSwitcher<bool> mStateSwitcher;

	public void ShowTip(bool isRankMatch, Rank showRank, string noBlessPropDescKey, string unSeasonMatch = "ui_daily_equip_suit_extra_rank_desc")
	{
		mStateSwitcher.SetState(isRankMatch);
		if (isRankMatch)
		{
			string seasonNameByRank = Services.SeasonName(showRank);
			mRankMatchText.SetKey(unSeasonMatch, seasonNameByRank);
		}
		else
		{
			mRankMatchText.SetKey(noBlessPropDescKey);
		}
	}
}

}
