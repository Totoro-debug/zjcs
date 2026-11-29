using UnityEngine;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;

namespace Zjcs.Official.ProfessionUI
{
    // The current original client accepts SubRank without reading it.
    public sealed class ArenaOpponentCombatRatingInfo : MonoBehaviour
    {
        [SerializeField] private MultiLanguageText mCombatRatingText;

        public void UpdateTargetInfo(object subRank, long combatRating)
        {
            mCombatRatingText.SetKey("{0}", CultureNumberArg.Compact(combatRating));
        }
    }
}
