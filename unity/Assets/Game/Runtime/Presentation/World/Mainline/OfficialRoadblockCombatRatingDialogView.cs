using System;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed class OfficialRoadblockCombatRatingDialogView : MonoBehaviour
    {
        public WorldMultiLanguageText StageName;
        public Image StageIcon;
        public Image BgIcon;
        public Transform IconSlot;
        public WorldMultiLanguageText FuncDescText;
        public Button TouchBtn;
        public WorldMultiLanguageText TouchBtnText;
        public Button LimitTipBtn;
        public WorldMultiLanguageText CombatRatingDesc;
        public WorldMultiLanguageText RankSuppressionDesc;
        public WorldStateSwitcher<bool> RankSuppressionSwitcher;
        public WorldStateSwitcher<bool> ConditionMetSwitcher;
        public GameObject[] InactiveSections;
        public WorldStageOperationWindowClickUi ClickUi;
        public WorldPopupWindow PopupWindow;

        private GameObject iconInstance;

        public void Show(
            OfficialMap11GateCatalog catalog,
            OfficialMap11GateCatalog.GateRule rule,
            long combatRating,
            bool rankSuppression,
            Action onUnlock,
            Action onLimitTip,
            Action onClose)
        {
            OfficialMap11GateUiHelper.BindLocalization(gameObject, catalog);
            OfficialMap11GateUiHelper.BindStageVisuals(
                catalog, rule.entityClassId, StageName, StageIcon, BgIcon, IconSlot,
                FuncDescText, InactiveSections, ref iconInstance);

            bool met = rankSuppression || combatRating >= rule.targetCombatRating;
            string reqStr = OfficialMap11GateUiHelper.FormatNumber(rule.targetCombatRating);
            string curStr = OfficialMap11GateUiHelper.FormatNumber(combatRating);

            RankSuppressionSwitcher?.SetState(rankSuppression);
            ConditionMetSwitcher?.SetState(met);

            if (CombatRatingDesc != null)
                CombatRatingDesc.SetKey("ui_roadblock_combat_rating_describe",
                    reqStr, OfficialMap11GateUiHelper.ColorHex(met), curStr);
            if (RankSuppressionDesc != null)
                RankSuppressionDesc.SetKey("ui_roadblock_combat_rating_rank_suppression_describe", reqStr);

            if (TouchBtn != null)
            {
                TouchBtn.onClick.RemoveAllListeners();
                if (onUnlock != null) TouchBtn.onClick.AddListener(() => onUnlock());
            }
            if (LimitTipBtn != null)
            {
                LimitTipBtn.onClick.RemoveAllListeners();
                if (onLimitTip != null) LimitTipBtn.onClick.AddListener(() => onLimitTip());
            }
            if (ClickUi != null)
                ClickUi.InitWindowClick(_ => onClose?.Invoke());
        }
    }
}
