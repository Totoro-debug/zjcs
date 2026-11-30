using UnityEngine;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class RankIsMatchDesc : MonoBehaviour
    {
        [SerializeField] private WorldMultiLanguageText mRankMatchText;
        [SerializeField] private WorldStateSwitcher<bool> mStateSwitcher;
        public IEquipmentDetailTextServices Texts { get; set; }

        public void ShowTip(bool isRankMatch, int showRank, string noBlessPropDescKey,
            string unSeasonMatch = "ui_daily_equip_suit_extra_rank_desc")
        {
            mStateSwitcher.SetState(isRankMatch);
            if (isRankMatch)
                mRankMatchText.SetKey(unSeasonMatch, Texts.SeasonNameByRank(showRank));
            else mRankMatchText.SetKey(noBlessPropDescKey);
        }
    }
}
