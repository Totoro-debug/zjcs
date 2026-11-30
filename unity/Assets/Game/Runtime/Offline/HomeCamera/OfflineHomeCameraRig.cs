using System;
using System.Linq;
using Cinemachine;
using UnityEngine;
using Zjcs.Official.HomeCamera;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.HomeCamera
{
    public sealed class OfflineHomeCameraRigBindings
    {
        public Transform Parent;
        public CinemachineBrain Output;
        public IInputOperationModule Input;
        public IDragControllerManager DragControllers;
        public IMapRootManagerProxy Map;
        public IBloomIntensityService Bloom;
        public Func<Vector3> PointerPosition;
        public Func<int> TouchCount;
        public Action<ActiveCameraControlManagerInfo> Activated;
        public Action<InactiveCameraControlManagerInfo> Deactivated;
    }

    // Owns the recovered scene subtree and its original camera-manager scope.
    // Rendering camera, input, drag stack, map and Bloom services are borrowed.
    public sealed class OfflineHomeCameraRig : IDisposable
    {
        readonly OfflineHomeCameraRigBindings bindings;
        readonly CameraSettingsValue settings;
        readonly GmCameraControlData gm = new GmCameraControlData();
        bool activated, disposed;
        GameObject staging;
        public GameObject Root { get; private set; }
        public CameraControlManager Manager { get; } = new CameraControlManager();
        public CameraControlBrain Brain { get; private set; }
        public DragControllerBase CurrentDragController => bindings.DragControllers.CurrentController;

        public OfflineHomeCameraRig(OfflineHomeCameraRigBindings bindings, HomeCameraAssets assets = null)
        {
            this.bindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
            if (!bindings.Parent || !bindings.Output || bindings.Input == null || bindings.DragControllers == null ||
                bindings.Map == null || bindings.Bloom == null || bindings.PointerPosition == null || bindings.TouchCount == null)
                throw new ArgumentException("Bind the scene's actual camera, input and settings services before activation.");
            assets = assets ? assets : HomeCameraAssets.LoadDefault();
            if (!assets.FreeCamera || !assets.Settings)
                throw new ArgumentException("Use the complete original HomeFreeCamera hierarchy and settings.", nameof(assets));
            settings = new CameraSettingsValue(assets.Settings);
            Manager.ActivePublisher = bindings.Activated;
            Manager.InactivePublisher = bindings.Deactivated;
            try {
                staging = new GameObject("InactiveHomeCameraBindings"); staging.SetActive(false);
                staging.transform.SetParent(bindings.Parent, false);
                Root = Object.Instantiate(assets.FreeCamera, staging.transform, false);
                Root.SetActive(false);
                Brain = Root.GetComponentsInChildren<CameraControlBrain>(true).Single();
                if (Brain.MonoProxy == null || !Brain.MonoProxy.VirCamera || !Brain.MonoProxy.CameraFollow)
                    throw new InvalidOperationException("Original Home camera references are incomplete.");
                Brain.MonoProxy.CinemachineBrain = bindings.Output;
                Inject(Brain);
                foreach (var drag in Root.GetComponentsInChildren<DragControllerBase>(true)) Inject(drag);
                foreach (var volume in Root.GetComponentsInChildren<BloomIntensityVolumeRefreshTrigger>(true))
                    volume.BloomIntensityService = bindings.Bloom;
                Root.AddComponent<OfflineHomeCameraRigLifetime>().Owner = this;
                Root.transform.SetParent(bindings.Parent, false);
                Root.SetActive(true);
                Object.Destroy(staging); staging = null;
            } catch { Dispose(); throw; }
        }

        internal void Activate()
        {
            if (disposed || activated) return;
            activated = true; Manager.Activate();
        }
        internal void Deactivate()
        {
            if (!activated) return;
            activated = false; Manager.Deactivate();
        }

        void Inject(object target)
        {
            if (target is CameraControlBrain brain) { brain.CameraControlManager = Manager; brain.InjectDependencies = Inject; }
            if (target is CameraBaseController controller) {
                controller.InputOperationModule = bindings.Input;
                controller.mCameraControlSettings = settings; controller.GmCameraControlData = gm;
            }
            if (target is CameraStoryController story) story.MapRootManagerProxy = bindings.Map;
            if (target is DragControllerBase drag) {
                drag.DragControllerManager = bindings.DragControllers;
                drag.PointerPosition = bindings.PointerPosition; drag.TouchCount = bindings.TouchCount;
            }
            if (target is IgnoreUIDragController input) input.InputOperationModule = bindings.Input;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Deactivate();
            if (Root) Root.SetActive(false);
            if (Brain) Brain.ClearController();
            Manager.Dispose();
            if (Root) Object.Destroy(Root);
            if (staging) Object.Destroy(staging);
            Root = null; staging = null;
        }
    }
}
