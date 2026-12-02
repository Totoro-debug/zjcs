using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.MainlandUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.MainlandUI
{
    // Owns the original main-page hierarchy and the original Main-scene UICamera.
    // The desktop Home frame resumes its previous render mode on disposal.
    public sealed class OfflineMainlandNativeScene : IDisposable, IMainlandFogServices
    {
        private readonly Canvas frame;
        private readonly RenderMode previousMode;
        private readonly Camera previousCamera;
        private readonly float previousPlaneDistance;
        private readonly UniversalAdditionalCameraData outputData;
        private readonly OfflineMainlandNativeBindings bindings;
        private readonly GameObject staging;
        private readonly CancellationTokenSource lifetime = new CancellationTokenSource();
        private OfflineMainlandScalableInput input;
        private GameObject cameraObject;
        private bool disposed;
        public MainlandPanel Panel { get; private set; }
        public Camera UiCamera { get; private set; }
        public bool HasFightRoot => false;

        public OfflineMainlandNativeScene(Camera output, Canvas frame, Transform parent,
            MainlandNativeAssets assets, OfflineMainlandNativeBindings bindings)
        {
            if (!output || !frame || !parent || !assets || bindings == null) throw new ArgumentNullException();
            this.frame = frame; this.bindings = bindings;
            previousMode = frame.renderMode; previousCamera = frame.worldCamera;
            previousPlaneDistance = frame.planeDistance;
            outputData = output.GetUniversalAdditionalCameraData();
            if (outputData.renderType != CameraRenderType.Base)
                throw new InvalidOperationException("The Home output must remain the base camera.");
            staging = new GameObject("MainlandDependencyBinding"); staging.SetActive(false);
            try
            {
                cameraObject = Object.Instantiate(assets.UICamera, staging.transform, false);
                cameraObject.SetActive(false); cameraObject.name = "UICamera";
                UiCamera = cameraObject.GetComponent<Camera>();
                if (!UiCamera || UiCamera.GetUniversalAdditionalCameraData().renderType != CameraRenderType.Overlay)
                    throw new InvalidOperationException("The original UICamera overlay binding is required.");
                input = new OfflineMainlandScalableInput(UiCamera);
                bindings.Input = input; bindings.Fog = this;
                bindings.Navigation.InstantiateUi = InstantiateUi;
                OfflineMainlandNativeBinding.Bind(cameraObject, bindings);
                cameraObject.transform.SetParent(output.transform.parent, false);
                outputData.cameraStack.Add(UiCamera);
                frame.renderMode = RenderMode.ScreenSpaceCamera; frame.worldCamera = UiCamera;
                // Original frame distance is retained. Its official UICamera is at z=-100.
                frame.planeDistance = previousPlaneDistance;
                cameraObject.SetActive(true);
                var root = InstantiateUi(assets.MainlandPanel, parent);
                Panel = root.GetComponent<MainlandPanel>();
                if (!Panel) throw new InvalidOperationException("Original MainlandPanel controller is unavailable.");
                bindings.StoryNodes.RegisterNode("MainlandPanel", root);
            }
            catch { Dispose(); throw; }
        }
        public GameObject InstantiateUi(GameObject prefab, Transform parent)
        {
            if (disposed || !prefab || !parent) throw new InvalidOperationException("Native mainland creation requires its live owner.");
            var root = Object.Instantiate(prefab, staging.transform, false);
            bool active = root.activeSelf; root.SetActive(false);
            try
            {
                OfflineMainlandNativeBinding.Bind(root, bindings);
                root.transform.SetParent(parent, false);
                root.SetActive(active);
                return root;
            }
            catch { Object.Destroy(root); throw; }
        }
        public void Show() => Panel.Show(lifetime.Token).Forget();
        public void Tick() { if (!disposed) input.Tick(); }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            lifetime.Cancel(); lifetime.Dispose();
            if (Panel)
            {
                bindings.StoryNodes.UnregisterNode("MainlandPanel");
                Panel.gameObject.SetActive(false); Object.Destroy(Panel.gameObject); Panel = null;
            }
            input?.Dispose(); input = null;
            if (frame) { frame.renderMode = previousMode; frame.worldCamera = previousCamera; frame.planeDistance = previousPlaneDistance; }
            if (outputData && UiCamera) outputData.cameraStack.Remove(UiCamera);
            if (cameraObject) { cameraObject.SetActive(false); Object.Destroy(cameraObject); }
            UiCamera = null;
            if (staging) Object.Destroy(staging);
        }
    }
}
