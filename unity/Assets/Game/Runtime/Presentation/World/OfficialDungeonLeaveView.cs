using System;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    // The existing local route host reuses the original confirmation hierarchy
    // for save/return and leave/settle; it does not start an online team request.
    public sealed class OfficialDungeonLeaveView : MonoBehaviour
    {
        public WorldMultiLanguageText TitleText, DescriptionText, SaveText, SettleText;
        public Button RefuseBtn, ConfirmBtn;
        public GameObject CountDownObject, CountDownSlider, DescriptionObject;
        public WorldStateSwitcher<bool> BtnStateSwitcher;
        public TMP_FontAsset LanguageFont;
        private UnityAction saveHandler, settleHandler;

        public void Bind(Action save, Action settle)
        {
            if (save == null) throw new ArgumentNullException(nameof(save));
            if (settle == null) throw new ArgumentNullException(nameof(settle));
            foreach (var text in GetComponentsInChildren<TMP_Text>(true)) text.font = LanguageFont;
            foreach (var text in GetComponentsInChildren<WorldMultiLanguageText>(true)) text.FontProvider = () => LanguageFont;
            if (saveHandler != null) RefuseBtn.onClick.RemoveListener(saveHandler);
            if (settleHandler != null) ConfirmBtn.onClick.RemoveListener(settleHandler);
            saveHandler = () => save(); settleHandler = () => settle();
            RefuseBtn.onClick.AddListener(saveHandler);
            ConfirmBtn.onClick.AddListener(settleHandler);
            SetText(TitleText, "离开副本路线");
            SetText(DescriptionText, "离开后按已通过行数结算当前评级奖励及房间掉落；未达到评级时仅结算房间掉落");
            SetText(SaveText, "保存并返回");
            SetText(SettleText, "离开并结算");
            BtnStateSwitcher.SetState(true);
            DescriptionObject.SetActive(true);
            CountDownObject.SetActive(false);
            CountDownSlider.SetActive(false);
        }

        private static void SetText(WorldMultiLanguageText target, string value)
        {
            target.Localizer = key => key;
            target.SetKey("{0}", value);
        }

        private void OnDestroy()
        {
            if (RefuseBtn != null && saveHandler != null) RefuseBtn.onClick.RemoveListener(saveHandler);
            if (ConfirmBtn != null && settleHandler != null) ConfirmBtn.onClick.RemoveListener(settleHandler);
        }
    }
}
