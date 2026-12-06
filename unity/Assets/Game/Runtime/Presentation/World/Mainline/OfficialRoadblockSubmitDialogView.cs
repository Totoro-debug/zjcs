using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed class OfficialRoadblockSubmitDialogView : MonoBehaviour
    {
        public WorldMultiLanguageText StageName;
        public Image StageIcon;
        public Image BgIcon;
        public Transform IconSlot;
        public WorldMultiLanguageText FuncDescText;
        public Button TouchBtn;
        public WorldMultiLanguageText TouchBtnText;
        public Button LimitTipBtn;
        public WorldStateSwitcher<bool> CanUnlockSwitch;
        public Transform SubmitItemSlot;
        public GameObject[] InactiveSections;
        public WorldStageOperationWindowClickUi ClickUi;
        public WorldPopupWindow PopupWindow;

        private GameObject iconInstance;
        private GameObject itemIconInstance;

        public void Show(
            OfficialMap11GateCatalog catalog,
            OfficialMap11GateCatalog.GateRule rule,
            int ownedCount,
            Action onUnlock,
            Action onLimitTip,
            Action onClose)
        {
            OfficialMap11GateUiHelper.BindLocalization(gameObject, catalog);
            OfficialMap11GateUiHelper.BindStageVisuals(
                catalog, rule.entityClassId, StageName, StageIcon, BgIcon, IconSlot,
                FuncDescText, InactiveSections, ref iconInstance);

            bool met = ownedCount >= rule.costItemAmount;
            CanUnlockSwitch?.SetState(met);

            if (itemIconInstance != null)
            {
                UnityEngine.Object.Destroy(itemIconInstance);
                itemIconInstance = null;
            }
            if (SubmitItemSlot != null)
            {
                var itemPrefab = Resources.Load<GameObject>("Map11/UI/ItemIconDefault");
                if (itemPrefab != null)
                {
                    itemIconInstance = UnityEngine.Object.Instantiate(itemPrefab, SubmitItemSlot, false);
                    Sprite qualitySprite = Resources.Load<OfficialMap11UiAssets>("Map11/UI/DynamicItems")?.quality;
                    string countText = $"<color=#{OfficialMap11GateUiHelper.ColorHex(met)}>{ownedCount}</color>/{rule.costItemAmount}";
                    var worldIcon = itemIconInstance.GetComponent<WorldItemIcon>();
                    if (worldIcon != null)
                    {
                        worldIcon.Init(catalog.FindItemSprite(rule.costItemId), qualitySprite, countText);
                    }
                    else
                    {
                        var countTmp = itemIconInstance.GetComponentInChildren<TMP_Text>(true);
                        if (countTmp != null) countTmp.text = countText;
                    }
                }
            }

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
