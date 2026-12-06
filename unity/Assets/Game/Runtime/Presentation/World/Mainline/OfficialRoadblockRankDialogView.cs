using System;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed class OfficialRoadblockRankDialogView : MonoBehaviour
    {
        public WorldMultiLanguageText StageName;
        public Image StageIcon;
        public Image BgIcon;
        public Transform IconSlot;
        public WorldMultiLanguageText FuncDescText;
        public Button TouchBtn;
        public WorldMultiLanguageText TouchBtnText;
        public Button LimitTouchBtn;
        public WorldMultiLanguageText LimitTouchBtnText;
        public WorldConditionItem RankCondition;
        public WorldConditionItem LevelCondition;
        public GameObject[] InactiveSections;
        public WorldStageOperationWindowClickUi ClickUi;
        public WorldPopupWindow PopupWindow;

        private GameObject iconInstance;

        public void Show(
            OfficialMap11GateCatalog catalog,
            OfficialMap11GateCatalog.GateRule rule,
            int playerSubRank,
            Action onUnlock,
            Action onLimitTip,
            Action onClose)
        {
            OfficialMap11GateUiHelper.BindLocalization(gameObject, catalog);
            OfficialMap11GateUiHelper.BindStageVisuals(
                catalog, rule.entityClassId, StageName, StageIcon, BgIcon, IconSlot,
                FuncDescText, InactiveSections, ref iconInstance);

            bool met = playerSubRank >= rule.targetSubRank;
            if (RankCondition != null)
            {
                string targetName = catalog.Localize(OfficialMap11GateUiHelper.SubRankKey(rule.targetSubRank));
                string playerName = catalog.Localize(OfficialMap11GateUiHelper.SubRankKey(playerSubRank));
                RankCondition.gameObject.SetActive(true);
                RankCondition.SetMet(met);
                RankCondition.SetDesc("entity_func_rank", targetName, OfficialMap11GateUiHelper.ColorHex(met), playerName);
            }
            if (LevelCondition != null)
                LevelCondition.gameObject.SetActive(false);

            if (TouchBtn != null)
            {
                TouchBtn.gameObject.SetActive(met);
                TouchBtn.onClick.RemoveAllListeners();
                if (onUnlock != null) TouchBtn.onClick.AddListener(() => onUnlock());
            }
            if (LimitTouchBtn != null)
            {
                LimitTouchBtn.gameObject.SetActive(!met);
                LimitTouchBtn.onClick.RemoveAllListeners();
                if (onLimitTip != null) LimitTouchBtn.onClick.AddListener(() => onLimitTip());
            }
            if (ClickUi != null)
                ClickUi.InitWindowClick(_ => onClose?.Invoke());
        }
    }
}
