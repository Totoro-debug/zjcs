using System;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    // Local confirmation hosts share the current original hierarchy. They bind
    // their own callbacks and text before enabling the native popup.
    public sealed class OfficialDungeonLeaveView : MonoBehaviour
    {
        public const string ResourcePath = "Dungeons/UI/DailyDungeonConfirmEnterPanel";
        public WorldMultiLanguageText TitleText, DescriptionText, SaveText, SettleText;
        public Button RefuseBtn, ConfirmBtn;
        public GameObject CountDownObject, CountDownSlider, DescriptionObject;
        public WorldStateSwitcher<bool> BtnStateSwitcher;
        public TMP_FontAsset LanguageFont;
        private UnityAction saveHandler, settleHandler;

        public static OfficialDungeonLeaveView Open(Transform parent, string name, Action<OfficialDungeonLeaveView> initialize)
        {
            if (parent == null) throw new ArgumentNullException(nameof(parent));
            if (initialize == null) throw new ArgumentNullException(nameof(initialize));
            var prefab = Resources.Load<GameObject>(ResourcePath);
            if (prefab == null) throw new InvalidOperationException("The current original confirmation panel is missing.");
            var staging = new GameObject("InactiveOriginalConfirmationStaging");
            staging.SetActive(false);
            GameObject root = null;
            try
            {
                root = Instantiate(prefab, staging.transform, false);
                root.SetActive(false);
                root.name = name;
                root.transform.SetParent(parent, false);
                root.transform.SetAsLastSibling();
                var view = root.GetComponent<OfficialDungeonLeaveView>();
                if (view == null) throw new InvalidOperationException("The current original confirmation view is unbound.");
                initialize(view);
                root.SetActive(true);
                root.GetComponent<WorldPopupWindow>().Show();
                return view;
            }
            catch
            {
                if (root != null) Destroy(root);
                throw;
            }
            finally { Destroy(staging); }
        }

        public void Bind(Action save, Action settle)
        {
            if (save == null) throw new ArgumentNullException(nameof(save));
            if (settle == null) throw new ArgumentNullException(nameof(settle));
            Bind("离开副本路线", "离开后按已通过行数结算当前评级奖励及房间掉落；未达到评级时仅结算房间掉落",
                "保存并返回", "离开并结算", save, settle);
        }

        public void Bind(string title, string description, string cancelLabel, string confirmLabel, Action cancel, Action confirm)
        {
            if (cancel == null) throw new ArgumentNullException(nameof(cancel));
            if (confirm == null) throw new ArgumentNullException(nameof(confirm));
            foreach (var text in GetComponentsInChildren<TMP_Text>(true)) text.font = LanguageFont;
            foreach (var text in GetComponentsInChildren<WorldMultiLanguageText>(true)) text.FontProvider = () => LanguageFont;
            if (saveHandler != null) RefuseBtn.onClick.RemoveListener(saveHandler);
            if (settleHandler != null) ConfirmBtn.onClick.RemoveListener(settleHandler);
            saveHandler = () => cancel(); settleHandler = () => confirm();
            RefuseBtn.onClick.AddListener(saveHandler);
            ConfirmBtn.onClick.AddListener(settleHandler);
            SetText(TitleText, title);
            SetText(DescriptionText, description);
            SetText(SaveText, cancelLabel);
            SetText(SettleText, confirmLabel);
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
