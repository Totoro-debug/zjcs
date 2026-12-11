using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.World
{
    public partial class OfficialWorldUiRenderer : IDisposable
    {
        public Transform OverlayRoot => canvasObject.transform;
        private readonly OfficialMap10UiCatalog catalog;
        private readonly Dictionary<string, OfficialBattleHudRenderer> renderers =
            new Dictionary<string, OfficialBattleHudRenderer>(StringComparer.Ordinal);
        private GameObject canvasObject;
        private readonly Dictionary<string, GameObject> nativePanels = new Dictionary<string, GameObject>();
        private CanvasScaler parentScaler;
        private Vector2 previousResolution;
        private CanvasScaler.ScreenMatchMode previousMatchMode;
        private float previousMatch;
        private CanvasScaler.ScaleMode previousScaleMode;
        private float previousReferencePixelsPerUnit, previousScaleFactor;
        private OfficialMap11UiData nativeData;

        public OfficialWorldUiRenderer(OfficialMap10UiCatalog catalog)
        {
            this.catalog = catalog != null ? catalog : throw new ArgumentNullException(nameof(catalog));
        }

        internal static GameObject CreateDialogCanvas(Transform parent, string name, int sortingOrder, bool stretch = false)
        {
            var root = new GameObject(name, typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler),
                typeof(GraphicRaycaster));
            root.transform.SetParent(parent, false);
            if (stretch)
            {
                var rect = (RectTransform)root.transform;
                rect.anchorMin = Vector2.zero;
                rect.anchorMax = Vector2.one;
                rect.sizeDelta = Vector2.zero;
                rect.anchoredPosition = Vector2.zero;
            }
            var canvas = root.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.overrideSorting = true;
            canvas.sortingOrder = sortingOrder;
            var scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1080, 1920);
            scaler.matchWidthOrHeight = .5f;
            return root;
        }

        public GameObject Mount(Transform parent, Action<string, GameObject> bind = null, int mapClassId = 10,
            OfficialMap11UiData nativeCatalog = null)
        {
            if (parent == null) throw new ArgumentNullException(nameof(parent));
            if (canvasObject != null) throw new InvalidOperationException("Official world UI is already mounted.");
            canvasObject = new GameObject("OfficialMap10UI", typeof(RectTransform), typeof(Canvas),
                typeof(CanvasScaler), typeof(GraphicRaycaster));
            canvasObject.transform.SetParent(parent, false);
            RectTransform canvasRect = (RectTransform)canvasObject.transform;
            canvasRect.anchorMin = Vector2.zero;
            canvasRect.anchorMax = Vector2.one;
            canvasRect.sizeDelta = Vector2.zero;
            canvasRect.anchoredPosition = Vector2.zero;
            // Canvas/CanvasScaler were enabled while this object was a root.
            // Discard that root's driven scale after nesting under the host.
            canvasRect.localScale = Vector3.one;
            Canvas canvas = canvasObject.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.overrideSorting = true;
            canvas.sortingOrder = 100;
            CanvasScaler scaler = canvasObject.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1080, 1920);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
            scaler.matchWidthOrHeight = 0f;

            // A nested CanvasScaler does not drive its root canvas. Keep the
            // same original world coordinate system on both entry paths.
            parentScaler = canvas.rootCanvas.GetComponent<CanvasScaler>();
            previousResolution = parentScaler.referenceResolution;
            previousMatchMode = parentScaler.screenMatchMode;
            previousMatch = parentScaler.matchWidthOrHeight;
            previousScaleMode = parentScaler.uiScaleMode;
            previousReferencePixelsPerUnit = parentScaler.referencePixelsPerUnit;
            previousScaleFactor = parentScaler.scaleFactor;
            parentScaler.uiScaleMode = scaler.uiScaleMode;
            parentScaler.referenceResolution = scaler.referenceResolution;
            parentScaler.screenMatchMode = scaler.screenMatchMode;
            parentScaler.matchWidthOrHeight = scaler.matchWidthOrHeight;

            var profile = OfficialMainlineMapProfile.Get(mapClassId);
            if (profile.HasNativeUi)
            {
                TMPro.TMP_SpriteAsset common = Resources.Load<TMPro.TMP_SpriteAsset>(profile.NativeUi("Common"));
                if (common == null) throw new System.IO.InvalidDataException("Official Common sprite asset is missing.");
                TMPro.MaterialReferenceManager.AddSpriteAsset(common.hashCode, common);
                // TMP resolves a named sprite tag by its current name. The original
                // asset retains a serialized hash from before it was renamed Common.
                TMPro.MaterialReferenceManager.AddSpriteAsset(TMPro.TMP_TextUtilities.GetSimpleHashCode(common.name), common);
                OfficialMap11UiData data = nativeCatalog ?? JsonUtility.FromJson<OfficialMap11UiData>(
                    Resources.Load<TextAsset>(profile.NativeUi("catalog")).text);
                nativeData = data;
                OfficialMap11CanvasScaler original = data.worldBindings.canvasScaler;
                parentScaler.uiScaleMode = (CanvasScaler.ScaleMode)original.scaleMode;
                parentScaler.referencePixelsPerUnit = original.referencePixelsPerUnit;
                parentScaler.scaleFactor = original.scaleFactor;
                parentScaler.referenceResolution = new Vector2(original.referenceResolution[0], original.referenceResolution[1]);
                parentScaler.screenMatchMode = (CanvasScaler.ScreenMatchMode)original.screenMatchMode;
                parentScaler.matchWidthOrHeight = original.matchWidthOrHeight;
                scaler.referenceResolution = parentScaler.referenceResolution;
                scaler.screenMatchMode = parentScaler.screenMatchMode;
                scaler.matchWidthOrHeight = parentScaler.matchWidthOrHeight;
                scaler.referencePixelsPerUnit = parentScaler.referencePixelsPerUnit;
            }

            OfficialBattleHudCatalog battleHud = OfficialBattleHudCatalog.LoadDefault();
            foreach (OfficialMap10UiPanel panel in catalog.Panels)
            {
                if (profile.HasNativeUi && panel.key == "WorldCanvas")
                {
                    var staging = mapClassId == 10 ? new GameObject("Inactive original world window binding") : null;
                    if (staging) staging.SetActive(false);
                    GameObject restored = UnityEngine.Object.Instantiate(Resources.Load<GameObject>(profile.NativeUi("WorldCanvas")),
                        staging ? staging.transform : null, false);
                    restored.name = panel.key;
                    if (mapClassId == 10)
                    {
                        restored.SetActive(false);
                        InitializeNativeWindows(restored, mapClassId, profile.NativeUiRoot, bind);
                        restored.transform.SetParent(null, false);
                        restored.SetActive(true);
                        UnityEngine.Object.Destroy(staging);
                    }
                    // The official prefab is a root screen canvas. Unity drives its
                    // serialized zero size/scale only when it remains a root canvas.
                    Canvas worldCanvas = restored.GetComponent<Canvas>();
                    worldCanvas.renderMode = RenderMode.ScreenSpaceOverlay;
                    if (mapClassId != 10) worldCanvas.sortingOrder = 99;
                    CanvasScaler worldScaler = restored.AddComponent<CanvasScaler>();
                    worldScaler.uiScaleMode = scaler.uiScaleMode;
                    worldScaler.referenceResolution = scaler.referenceResolution;
                    worldScaler.screenMatchMode = scaler.screenMatchMode;
                    worldScaler.matchWidthOrHeight = scaler.matchWidthOrHeight;
                    worldScaler.referencePixelsPerUnit = scaler.referencePixelsPerUnit;
                    if (restored.GetComponent<GraphicRaycaster>() == null) restored.AddComponent<GraphicRaycaster>();
                    UnityEngine.Object.DontDestroyOnLoad(restored);
                    nativePanels.Add(panel.key, restored);
                    foreach (Transform child in restored.GetComponentsInChildren<Transform>(true))
                    {
                        // Native paths retain the official hierarchy for the existing control binder.
                        string relative = UnityPath(restored.transform, child);
                        bind?.Invoke("/" + panel.key + relative, child.gameObject);
                    }
                    (NativeWindows?.SceneUi.WorldPanel ?? restored.GetComponent<Zjcs.Official.WorldUI.WorldPanel>()).Initialize(false);
                    continue;
                }
                if (profile.HasNativeUi && (panel.key == "TalkDialog" || panel.key == "OptionTalkDialog"))
                {
                    if (mapClassId == 10) continue; // The original factory creates these per popup operation.
                    GameObject prefab = Resources.Load<GameObject>(profile.NativeUi("") + panel.key);
                    if (prefab == null) throw new System.IO.InvalidDataException("Native dialogue prefab missing: Map11/UI/" + panel.key);
                    GameObject restored = UnityEngine.Object.Instantiate(prefab,
                        canvasObject.transform, false);
                    restored.name = panel.key;
                    restored.SetActive(false);
                    var fields = Array.Find(nativeData.components, value => value.panel == panel.key
                        && (value.type == "TalkDialog" || value.type == "OptionTalkDialogPanel")).fields;
                    DialogueBackgroundAppearance.Apply(restored);
                    restored.transform.Find(fields.mBlackBgImg.Substring(panel.key.Length + 2)).GetComponent<Image>().color = fields.mBlackBgColorDarkLess;
                    nativePanels.Add(panel.key, restored);
                    foreach (Transform child in restored.GetComponentsInChildren<Transform>(true))
                        bind?.Invoke("/" + panel.key + UnityPath(restored.transform, child), child.gameObject);
                    continue;
                }
                var renderer = new OfficialBattleHudRenderer(battleHud, catalog.FindSprite);
                GameObject panelObject = renderer.CreateSubtree(panel.BuildRoot(), canvasObject.transform, bind);
                panelObject.name = panel.key;
                if (panel.key == "WorldCanvas")
                {
                    // The original root Canvas drives its serialized zero scale
                    // and size. This reconstructed subtree borrows a host Canvas.
                    var root = panelObject.GetComponent<RectTransform>();
                    root.localScale = Vector3.one;
                    root.anchorMin = Vector2.zero; root.anchorMax = Vector2.one;
                    root.anchoredPosition = Vector2.zero; root.sizeDelta = Vector2.zero;
                }
                if (panel.key == "TalkDialog" || panel.key == "OptionTalkDialog")
                {
                    RestoreLegacyDialogueLayout(panelObject);
                    DialogueBackgroundAppearance.Apply(panelObject);
                }
                if (panel.key != "WorldCanvas") panelObject.SetActive(false);
                renderers.Add(panel.key, renderer);
            }
            return canvasObject;
        }

        private static void RestoreLegacyDialogueLayout(GameObject panel)
        {
            // The legacy panel payload omitted SafeArea and decoded TMP wrapping
            // incorrectly. Fields verified against current source; see the dialogue
            // layout source manifest. Preserve the original child rectangles.
            var safe = panel.transform.Find("Content").gameObject
                .AddComponent<Zjcs.Official.WorldUI.WorldSafeArea>();
            safe.DisableBottomAdapt = true;
            var text = panel.transform.Find("Content/CharacterAndTalkContent/TalkContent/TalkText")
                .GetComponent<TMPro.TMP_Text>();
            text.enableWordWrapping = true;
            text.enableAutoSizing = true;
            text.fontSizeMin = 18;
            text.fontSizeMax = 42;
            text.fontSize = 42;
        }

        public GameObject Find(string panelKey, string path)
        {
            if (nativePanels.TryGetValue(panelKey, out GameObject panel))
            {
                if (!panel) return null;
                string relative = path.Substring(("/" + panelKey).Length).TrimStart('/');
                return relative.Length == 0 ? panel : panel.transform.Find(relative)?.gameObject;
            }
            return renderers.TryGetValue(panelKey, out OfficialBattleHudRenderer renderer)
                ? renderer.Find(path) : null;
        }

        public bool SetText(string panelKey, string path, string value)
        {
            if (nativePanels.ContainsKey(panelKey))
            {
                TMPro.TMP_Text text = Find(panelKey, path)?.GetComponent<TMPro.TMP_Text>();
                if (text == null) return false;
                text.text = value ?? string.Empty;
                return true;
            }
            return renderers.TryGetValue(panelKey, out OfficialBattleHudRenderer renderer)
                && renderer.SetText(path, value);
        }

        public bool SetSprite(string panelKey, string path, Sprite sprite)
        {
            if (nativePanels.ContainsKey(panelKey))
            {
                Image image = Find(panelKey, path)?.GetComponent<Image>();
                if (image == null) return false;
                image.sprite = sprite;
                return true;
            }
            return renderers.TryGetValue(panelKey, out OfficialBattleHudRenderer renderer)
                && renderer.SetSprite(path, sprite);
        }

        public bool SetNodeActive(string panelKey, string path, bool active)
        {
            if (nativePanels.ContainsKey(panelKey))
            {
                GameObject node = Find(panelKey, path);
                if (node == null) return false;
                node.SetActive(active);
                return true;
            }
            return renderers.TryGetValue(panelKey, out OfficialBattleHudRenderer renderer)
                && renderer.SetActive(path, active);
        }

        public void SetOptionChoicesVisible(bool visible)
        {
            if (nativeData == null) return;
            var fields = Array.Find(nativeData.components, value => value.panel == "OptionTalkDialog"
                && value.type == "OptionTalkDialogPanel").fields;
            SetNodeActive("OptionTalkDialog", fields.mClickMask, visible);
            SetNodeActive("OptionTalkDialog", fields.mDarkMask, visible);
        }

        public bool SetPanelActive(string panelKey, bool active)
        {
            if (canvasObject == null) throw new InvalidOperationException("Mount the official Map10 UI before changing panel state.");
            if (NativeWindows != null && (panelKey == "TalkDialog" || panelKey == "OptionTalkDialog"))
            {
                if (active) { if (!IsNativePanelOpen(panelKey)) OpenNativeDialogue(panelKey, null); }
                else NativeWindows.Close(panelKey);
                RefreshNativeWorldHudVisibility();
                return true;
            }
            if (nativePanels.TryGetValue(panelKey, out GameObject native))
            {
                native.SetActive(active);
                if (panelKey == "TalkDialog" || panelKey == "OptionTalkDialog")
                {
                    bool storyVisible = nativePanels.TryGetValue("TalkDialog", out GameObject talk) && talk.activeSelf
                        || nativePanels.TryGetValue("OptionTalkDialog", out GameObject options) && options.activeSelf;
                    var world = nativePanels["WorldCanvas"].GetComponent<Zjcs.Official.WorldUI.WorldPanel>();
                    if (storyVisible) world.HideUI(); else world.ShowUI();
                    // ECActionHideUIView also calls SetActiveUIVisible on the
                    // current scene's UI root, including dynamically loaded HUD.
                    Transform panelContent = nativePanels["WorldCanvas"].transform.Find("Content/Content/WorldPanel");
                    panelContent.gameObject.SetActive(!storyVisible);
                }
                return true;
            }
            Transform panel = canvasObject.transform.Find(panelKey);
            if (panel == null) return false;
            panel.gameObject.SetActive(active);
            return true;
        }

        public void Dispose()
        {
            NativeWindows?.Dispose(); NativeWindows = null;
            renderers.Clear();
            foreach (GameObject native in nativePanels.Values)
                if (native != null) UnityEngine.Object.Destroy(native);
            nativePanels.Clear();
            if (parentScaler != null)
            {
                parentScaler.referenceResolution = previousResolution;
                parentScaler.screenMatchMode = previousMatchMode;
                parentScaler.matchWidthOrHeight = previousMatch;
                parentScaler.uiScaleMode = previousScaleMode;
                parentScaler.referencePixelsPerUnit = previousReferencePixelsPerUnit;
                parentScaler.scaleFactor = previousScaleFactor;
                parentScaler = null;
            }
            if (canvasObject != null) UnityEngine.Object.Destroy(canvasObject);
            canvasObject = null;
        }

        private static string UnityPath(Transform root, Transform child)
        {
            string path = string.Empty;
            for (Transform cursor = child; cursor != root; cursor = cursor.parent) path = "/" + cursor.name + path;
            return path;
        }
    }
}
