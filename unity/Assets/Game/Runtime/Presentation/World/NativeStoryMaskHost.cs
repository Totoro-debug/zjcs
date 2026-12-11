using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Official.StoryMasks;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    // All chapters use the same native global mask. The map supplies its existing
    // overlay root; no chapter creates mask geometry or simulates button input.
    public sealed class NativeStoryMaskHost : MonoBehaviour, IStoryMaskHost
    {
        [Serializable] private sealed class HintEntry { public string Key, Text; }
        [Serializable] private sealed class HintDocument { public string Manifest; public HintEntry[] Entries; }
        private static Dictionary<string, string> initialHints;

        public static string LocalizeInitialHint(string key)
        {
            if (initialHints == null)
            {
                var asset = Resources.Load<TextAsset>("StoryUI/initial-mask-hints");
                var data = asset ? JsonUtility.FromJson<HintDocument>(asset.text) : null;
                if (data == null || string.IsNullOrEmpty(data.Manifest) || data.Entries == null)
                    throw new InvalidOperationException("Selected original onboarding mask hints are unavailable.");
                initialHints = data.Entries.ToDictionary(entry => entry.Key, entry => entry.Text);
            }
            return initialHints.TryGetValue(key, out var text) ? text : null;
        }

        private Transform windowsRoot;
        private GameObject lastWindow;
        private bool opening;
        private NativeStoryWindowState nativeWindows;
        public StoryMaskManager Manager { get; private set; }
        public GameObject LastNonTipWindow => FindLastWindow();
        public event Action<GameObject> OnWindowClosing;
        public event Action<GameObject> OnWindowClosed;
        public event Action<bool> OnOpeningWindowStateChanged;

        public void BindNativeWindows(NativeStoryWindowState windows)
        {
            if (nativeWindows != null)
            {
                nativeWindows.OnWindowClosing -= NativeWindowClosing;
                nativeWindows.OnWindowClosed -= NativeWindowClosed;
                nativeWindows.OnOpeningWindowStateChanged -= NativeOpeningChanged;
            }
            nativeWindows = windows;
            lastWindow = null;
            opening = false;
            if (nativeWindows != null)
            {
                nativeWindows.OnWindowClosing += NativeWindowClosing;
                nativeWindows.OnWindowClosed += NativeWindowClosed;
                nativeWindows.OnOpeningWindowStateChanged += NativeOpeningChanged;
            }
        }

        private void NativeWindowClosing(GameObject window) => OnWindowClosing?.Invoke(window);
        private void NativeWindowClosed(GameObject window) => OnWindowClosed?.Invoke(window);
        private void NativeOpeningChanged(bool value) => OnOpeningWindowStateChanged?.Invoke(value);

        public static NativeStoryMaskHost Create(Transform root, Func<string, string> localize = null)
        {
            GameObject prefab = Resources.Load<GameObject>("StoryUI/Mask/StoryMask");
            if (!prefab) throw new InvalidOperationException("Original native StoryMask is not packaged.");
            var staging = new GameObject("Story mask inactive binding", typeof(RectTransform));
            staging.SetActive(false);
            staging.transform.SetParent(root, false);
            var stagingRect = staging.GetComponent<RectTransform>();
            stagingRect.anchorMin = Vector2.zero;
            stagingRect.anchorMax = Vector2.one;
            stagingRect.offsetMin = stagingRect.offsetMax = Vector2.zero;
            GameObject instance = Instantiate(prefab, staging.transform, false);
            var host = instance.AddComponent<NativeStoryMaskHost>();
            host.windowsRoot = root;
            Canvas rootCanvas = root.GetComponentInParent<Canvas>();
            foreach (Canvas canvas in instance.GetComponentsInChildren<Canvas>(true))
                canvas.worldCamera = rootCanvas ? rootCanvas.worldCamera : null;
            var view = instance.GetComponent<StoryMask>();
            host.Manager = new StoryMaskManager(view, host);
            if (localize != null)
            {
                void BindLanguage(GameObject target)
                {
                    foreach (var label in target.GetComponentsInChildren<WorldMultiLanguageText>(true))
                        label.Localizer = localize;
                }
                BindLanguage(instance);
                var initialize = view.MaskAssetProxy.Initialize;
                view.MaskAssetProxy.Initialize = target => { initialize(target); BindLanguage(target); };
            }
            host.Manager.Enable();
            instance.transform.SetParent(root, false);
            Destroy(staging);
            return host;
        }

        public GameObject LoadPrefab(string originalGuid)
        {
            if (originalGuid != "8578cbcb823445046ba91b8e152fe61b")
                throw new InvalidOperationException("Unbound original story mask GUID: " + originalGuid);
            return Resources.Load<GameObject>("StoryUI/Mask/Mask");
        }

        private GameObject FindLastWindow()
        {
            if (nativeWindows != null) return nativeWindows.LastNonTipWindow;
            if (!windowsRoot) return null;
            WorldPopupWindow last = null;
            foreach (var popup in windowsRoot.GetComponentsInChildren<WorldPopupWindow>(false))
            {
                var metadata = popup.GetComponent<NativeStoryWindowMetadata>();
                if (metadata && metadata.WindowType == 3) continue; // Original WindowType.Tip.
                if (!last || (popup.Canvas ? popup.Canvas.sortingOrder : 0) >= (last.Canvas ? last.Canvas.sortingOrder : 0)) last = popup;
            }
            return last ? last.gameObject : null;
        }

        private void Update()
        {
            if (nativeWindows != null) return;
            GameObject current = FindLastWindow();
            if (current != lastWindow)
            {
                if (lastWindow) { OnWindowClosing?.Invoke(lastWindow); OnWindowClosed?.Invoke(lastWindow); }
                lastWindow = current;
            }
            var popup = current ? current.GetComponent<WorldPopupWindow>() : null;
            bool nowOpening = popup && popup.State == WorldPopupWindow.EState.Showing;
            if (opening != nowOpening) { opening = nowOpening; OnOpeningWindowStateChanged?.Invoke(opening); }
        }

        private void OnEnable() => Manager?.Enable();
        private void OnDisable() => Manager?.Disable();
        private void OnDestroy() => BindNativeWindows(null);
    }
}
