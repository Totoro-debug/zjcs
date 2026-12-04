using System;
using System.Linq;
using System.Threading.Tasks;
using Cinemachine;
using UnityEngine;
using Zjcs.Official.World.NativeCamera;
using Zjcs.Official.StoryNodes;
using HomeCamera = Zjcs.Official.HomeCamera;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.World.NativeCamera
{
    public sealed class WorldCameraRigBindings
    {
        public Transform Parent;
        public GameObject MapRoot;
        public Vector3 GridOrigin;
        public Vector2Int GridSize;
        public ICameraMapCharacters Characters;
        public IWorldCameraPlayer Player;
        public IStoryNodeRegisterMgr StoryNodes;
        public Func<Vector3, Task> PrepareInstantly;
        public Action<CameraControlBrain> ControlBrainChanged;
        public HomeCamera.IBloomIntensityService Bloom;
        public HomeCamera.ICameraPerformanceSetting Performance;
        public HomeCamera.ICameraWindowEvents Windows;
        public HomeCamera.ICameraSceneEvents Scenes;
        public HomeCamera.IInputOperationModule Input;
        public Func<Vector3> PointerPosition;
        public Func<int> TouchCount;
        public Action<Camera> ConfigureOutput;
    }

    // Owns the complete recovered shared prefab. Services are injected while
    // inactive so the original Awake/Start/character lifecycle sees real owners.
    public sealed class OfflineWorldCameraRig : IWorldCameraRootManager, IDisposable
    {
        private readonly WorldCameraRigBindings bindings;
        private GameObject staging;
        private bool disposed;
        private WorldCameraInputBinding input;
        public GameObject Root { get; private set; }
        public Camera Camera { get; private set; }
        public CameraControlBrain Brain { get; private set; }
        public OfflineMap13CameraServices Services { get; private set; }
        public GameObject MapRoot => bindings.MapRoot;
        public CameraGridGround GridGround => Services.GridGround;

        public OfflineWorldCameraRig(WorldCameraRigBindings bindings, WorldCameraAssets assets = null)
        {
            this.bindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
            if (!bindings.Parent || !bindings.MapRoot || bindings.Characters == null || bindings.Player == null
                || bindings.StoryNodes == null || bindings.PrepareInstantly == null || bindings.ControlBrainChanged == null
                || bindings.Bloom == null || bindings.Performance == null || bindings.Windows == null || bindings.Scenes == null
                || bindings.Input == null || bindings.PointerPosition == null || bindings.TouchCount == null)
                throw new ArgumentException("Bind the actual map, character, player, camera, render and input services.");
            assets = assets ? assets : WorldCameraAssets.LoadDefault();
            try
            {
                Services = new OfflineMap13CameraServices(assets.Settings, bindings.MapRoot,
                    bindings.GridOrigin, bindings.GridSize, bindings.PrepareInstantly);
                Services.PointerPosition = bindings.PointerPosition; Services.TouchCount = bindings.TouchCount;
                input = new WorldCameraInputBinding(bindings.Input, Services.Input);
                staging = new GameObject("InactiveWorldCameraBindings"); staging.SetActive(false);
                staging.transform.SetParent(bindings.Parent, false);
                Root = Object.Instantiate(assets.Prefab, staging.transform, false); Root.SetActive(false);
                Brain = Root.GetComponentsInChildren<CameraControlBrain>(true).Single();
                Camera = Root.GetComponentsInChildren<Camera>(true).Single();
                bindings.ConfigureOutput?.Invoke(Camera);
                Brain.MonoProxy.CinemachineBrain = Camera.GetComponent<CinemachineBrain>();
                Services.Inject(Brain);
                foreach (var drag in Root.GetComponentsInChildren<DragControllerBase>(true)) Services.Inject(drag);
                foreach (var character in Root.GetComponentsInChildren<MapMeCharacterUIBase>(true))
                    character.MapMyCharacterManager = bindings.Characters;
                foreach (var initializer in Root.GetComponentsInChildren<WorldCameraIniter>(true))
                {
                    initializer.MapMyCharacterManager = bindings.Characters;
                    initializer.WorldPlayer = bindings.Player; initializer.RootManager = this;
                }
                foreach (var register in Root.GetComponentsInChildren<StoryNodeRegister>(true))
                    register.NodeRegisterManager = bindings.StoryNodes;
                foreach (var listener in Root.GetComponentsInChildren<AudioListenerFollowZ>(true))
                    listener.CameraControlManager = Services;
                foreach (var volume in Root.GetComponentsInChildren<HomeCamera.BloomIntensityVolumeRefreshTrigger>(true))
                    volume.BloomIntensityService = bindings.Bloom;
                foreach (var performance in Root.GetComponentsInChildren<HomeCamera.CameraPerformanceSetter>(true))
                    performance.BloomIntensityService = bindings.Bloom;
                foreach (var culler in Root.GetComponentsInChildren<HomeCamera.CameraSceneLayerCuller>(true))
                {
                    culler.PerformanceSetting = bindings.Performance;
                    culler.WindowEvents = bindings.Windows; culler.SceneEvents = bindings.Scenes;
                }
                Root.transform.SetParent(bindings.Parent, false); Root.SetActive(true);
                Object.Destroy(staging); staging = null;
            }
            catch { Dispose(); throw; }
        }

        public Task PrepareInstantly(Vector3 position) => bindings.PrepareInstantly(position);
        public void SetCameraControlBrain(CameraControlBrain brain) => bindings.ControlBrainChanged(brain);

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            input?.Dispose(); input = null;
            if (Root) Root.SetActive(false);
            if (Brain) Brain.ClearController();
            // Destruction runs the original initializer/audio/registry cleanup
            // before the borrowed dependencies are released by their map owner.
            if (Root) Object.Destroy(Root);
            if (staging) Object.Destroy(staging);
            Services?.Dispose();
            Root = null; Camera = null; Brain = null; staging = null;
        }
    }
}
