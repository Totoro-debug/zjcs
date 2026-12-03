using System;
using UnityEngine;
using TMPro;
using Zjcs.Offline.PartnersUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private NativeSystemMessageOwner nativeSystemMessages;

        private void EnsureNativeSystemMessages()
        {
            if (!nativeSystemMessages) {
                nativeSystemMessages = canvas.gameObject.AddComponent<NativeSystemMessageOwner>();
                nativeSystemMessages.Initialize(key => key == "{0}" ? key : catalog.LocalizedText(key, key));
            }
            noticeRoot = nativeSystemMessages.Root;
            toast = nativeSystemMessages.Text;
        }

        private void ShowNativeSystemMessage(string message)
        {
            EnsureNativeSystemMessages();
            nativeSystemMessages.Show(message);
        }
    }

    // The native panel owns its animator, stay time, sorting and font instance.
    // Its lifetime follows the local scene canvas, including exceptional teardown.
    internal sealed class NativeSystemMessageOwner : MonoBehaviour
    {
        private readonly SystemMessageSource messages = new SystemMessageSource();
        private GameObject root;
        private SystemMessageFontBinding fonts;
        private IDisposable overlayLayer;
        internal GameObject Root => root;
        internal TextMeshProUGUI Text => root.GetComponent<SystemMsgPanel>().MsgText.GetComponent<TextMeshProUGUI>();

        internal void Initialize(Func<string, string> localize)
        {
            var prefab = Resources.Load<GameObject>("UI/SystemMessages/SystemMsgPanel");
            if (!prefab) throw new InvalidOperationException("The original system-message panel is unbound.");
            var staging = new GameObject("HomeSystemMessageBinding", typeof(RectTransform));
            staging.SetActive(false); staging.transform.SetParent(transform, false);
            try {
                root = Object.Instantiate(prefab, staging.transform, false);
                root.GetComponent<SystemMsgPanel>().Messages = messages;
                fonts = new SystemMessageFontBinding(root);
                foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = localize;
                overlayLayer = OfflineUiWindowLayers.RegisterOverlay(root.transform);
                root.transform.SetParent(transform, false);
            }
            catch { Release(); throw; }
            finally { Object.Destroy(staging); }
        }

        internal void Show(string message)
        {
            root.SetActive(true);
            messages.SystemMsg(message);
        }
        private void OnDestroy() => Release();
        private void Release()
        {
            overlayLayer?.Dispose(); overlayLayer = null;
            if (root) { root.SetActive(false); Object.Destroy(root); }
            root = null; fonts?.Dispose(); fonts = null;
        }
    }
}
