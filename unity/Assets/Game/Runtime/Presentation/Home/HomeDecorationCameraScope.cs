using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Cinemachine;
using UnityEngine;
using UnityEngine.EventSystems;
using Zjcs.Offline.HomeCamera;
using Zjcs.Offline.HomeSceneInput;
using Zjcs.Official.HomeCamera;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    // A native editing camera takes over the retained city render camera for
    // one window, then restores its complete view/lens state to its scene owner.
    internal sealed class HomeDecorationCameraScope : IDisposable, IMapRootManagerProxy, IEventSystemManager
    {
        readonly Camera output;
        readonly CinemachineBrain outputBrain;
        readonly bool ownsBrain, brainEnabled;
        readonly Vector3 position;
        readonly Quaternion rotation;
        readonly bool orthographic;
        readonly float size, near, far, fov;
        readonly OfflineHomeSceneInput sceneInput;
        Action restorePointer;
        bool held, disposed;
        public OfflineHomeCameraRig Rig { get; private set; }
        public InputOperationModule Input { get; }
        public BloomIntensityService Bloom { get; }

        public HomeDecorationCameraScope(Camera output, Transform parent, OfflineHomeSceneInput sceneInput, string settingsPath)
        {
            this.output = output ? output : throw new ArgumentNullException(nameof(output));
            this.sceneInput = sceneInput ?? throw new ArgumentNullException(nameof(sceneInput));
            position = output.transform.position; rotation = output.transform.rotation;
            size = output.orthographicSize; orthographic = output.orthographic;
            near = output.nearClipPlane; far = output.farClipPlane; fov = output.fieldOfView;
            outputBrain = output.GetComponent<CinemachineBrain>(); ownsBrain = !outputBrain;
            if (ownsBrain) outputBrain = output.gameObject.AddComponent<CinemachineBrain>();
            brainEnabled = outputBrain.enabled;
            try {
                var settings = new HomeCameraSettingsStore(settingsPath);
                Bloom = new BloomIntensityService(settings.Current, settings.Legacy, new HomeCameraDesktopDevice());
                Bloom.Initialize();
                Input = new InputOperationModule(new IInputOperation[] { new GlobalZoomOperation(),
                    new GlobalDragEndOperation(), new GlobalDragOperation(),
                    new IgnoreUIDragBeginOperation { EventSystemManager = this },
                    new IgnoreUIZoomBeginOperation { EventSystemManager = this } }) { Enable = true };
                if (!sceneInput.UsesDesktopPointer) BindInjectedPointer();
                outputBrain.enabled = true;
                Rig = new OfflineHomeCameraRig(new OfflineHomeCameraRigBindings {
                    Parent = parent, Output = outputBrain, Input = Input, DragControllers = new DragControllerManager(),
                    Map = this, Bloom = Bloom, PointerPosition = () => CameraPointerInput.MousePosition,
                    TouchCount = () => CameraPointerInput.TouchCount });
                var transposer = Rig.Brain.MonoProxy.VirCamera.GetCinemachineComponent<CinemachineTransposer>();
                if (!transposer) throw new InvalidOperationException("Original Home camera transposer is unavailable.");
                Rig.Brain.SetViewPos(position - transposer.m_FollowOffset, true);
                Rig.Brain.SetViewSize(size);
            } catch { Dispose(); throw; }
        }
        void BindInjectedPointer()
        {
            var down = CameraPointerInput.MouseButtonDown; var button = CameraPointerInput.MouseButton;
            var pointer = CameraPointerInput.Position; var touches = CameraPointerInput.Touches; var touch = CameraPointerInput.Touch;
            restorePointer = () => { CameraPointerInput.MouseButtonDown = down; CameraPointerInput.MouseButton = button;
                CameraPointerInput.Position = pointer; CameraPointerInput.Touches = touches; CameraPointerInput.Touch = touch; };
            CameraPointerInput.MouseButtonDown = index => index == 0 && sceneInput.Pointer.LeftDown;
            CameraPointerInput.MouseButton = index => index == 0 && held;
            CameraPointerInput.Position = () => sceneInput.Pointer.Position;
            CameraPointerInput.Touches = () => 0;
            CameraPointerInput.Touch = _ => throw new InvalidOperationException("Injected mouse input has no touches.");
        }
        internal void Tick()
        {
            if (disposed) return;
            if (!sceneInput.UsesDesktopPointer) {
                if (sceneInput.Pointer.LeftDown) held = true;
                if (sceneInput.Pointer.LeftUp) held = false;
            }
            Input.Update();
        }
        public GameObject MapRoot => null;
        public CameraGridGround GridGround => null;
        public Task PrepareInstantly(Vector3 point) => Task.CompletedTask;
        public bool EventSystemValid => EventSystem.current;
        public bool TryGetFirstRaycastResult(Vector2 point, out RaycastResult result)
        {
            var hits = new List<RaycastResult>();
            EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = point }, hits);
            result = hits.Count > 0 ? hits[0] : default;
            return hits.Count > 0;
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (Input != null) Input.Enable = false;
            Rig?.Dispose(); Rig = null;
            restorePointer?.Invoke(); restorePointer = null;
            if (outputBrain) {
                outputBrain.enabled = ownsBrain ? false : brainEnabled;
                if (ownsBrain) Object.Destroy(outputBrain);
            }
            if (output) {
                output.transform.SetPositionAndRotation(position, rotation);
                output.orthographic = orthographic; output.orthographicSize = size;
                output.nearClipPlane = near; output.farClipPlane = far; output.fieldOfView = fov;
            }
        }
    }
}
