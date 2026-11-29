using UnityEngine;

namespace Zjcs.Official.WorldUI
{
    /// <summary>SafeArea.SetDefaultSize / ApplySafeAreaIsolated for a Windows portrait canvas.</summary>
    [DefaultExecutionOrder(-1)]
    public sealed class WorldSafeArea : MonoBehaviour
    {
        public float PaddingTop, PaddingBottom;
        public bool DisableTopAdapt, DisableBottomAdapt;
        private int width, height;
        private bool dirty;
        // Official SafeArea.Awake resets even a disabled component's rectangle.
        private void Awake() => SetDefaultSize();
        private void OnEnable() => Apply();
        private void Start() => Apply();
        // SafeArea.OnRectTransformDimensionsChange marks the initialized panel dirty.
        private void OnRectTransformDimensionsChange() => dirty = true;
        private void LateUpdate() { if (dirty || width != Screen.width || height != Screen.height) Apply(); }

        private void Apply()
        {
            Canvas canvas = GetComponentInParent<Canvas>();
            if (canvas == null) return;
            RectTransform root = canvas.rootCanvas.transform as RectTransform;
            RectTransform self = transform as RectTransform;
            if (root == null || self == null) return;
            Canvas.ForceUpdateCanvases();
            width = Screen.width;
            height = Screen.height;
            if (width <= 0 || height <= 0) return;
            Rect safe = Screen.safeArea;
            // ScreenWidthAdapterUtils.GetSystemUISafeArea converts each axis
            // using the root rectangle, including camera/world-space canvases.
            Vector2 size = root.rect.size;
            float xFactor = size.x / width, yFactor = size.y / height;
            float xMin = Mathf.Max(0f, safe.xMin * xFactor);
            float xMax = Mathf.Min(size.x, safe.xMax * xFactor);
            float yMin = Mathf.Max(0f, safe.yMin * yFactor);
            float yMax = Mathf.Min(size.y, safe.yMax * yFactor);
            float bottom = DisableBottomAdapt ? 0f : yMin + PaddingBottom;
            float top = DisableTopAdapt ? size.y : yMax + PaddingTop;
            var area = new Rect(xMin, bottom, Mathf.Max(0f, xMax - xMin), Mathf.Max(0f, top - bottom));
            SetDefaultSize();
            self.sizeDelta += area.size - self.rect.size;
            var corners = new Vector3[4];
            root.GetWorldCorners(corners);
            Vector3 origin = self.worldToLocalMatrix.MultiplyPoint3x4(corners[0]);
            self.anchoredPosition += new Vector2(origin.x + area.x, origin.y + area.y);
            dirty = false;
        }

        private void SetDefaultSize()
        {
            var self = transform as RectTransform;
            if (self == null) return;
            self.anchorMin = Vector2.zero;
            self.anchorMax = Vector2.one;
            self.pivot = Vector2.zero;
            self.sizeDelta = Vector2.zero;
            self.anchoredPosition = Vector2.zero;
        }
    }
}
