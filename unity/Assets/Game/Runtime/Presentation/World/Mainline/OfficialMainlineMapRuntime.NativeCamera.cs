using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;
using Cysharp.Threading.Tasks;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Offline.HomeCamera;
using Zjcs.Offline.State;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Official.WorldUI;
using HomeCamera = Zjcs.Official.HomeCamera;
using NativeCamera = Zjcs.Official.World.NativeCamera;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfflineWorldCameraSession nativeWorldCamera;
        private HomeCamera.InputOperationModule nativeWorldCameraInput;
        private NativeWorldCameraEvents nativeWorldCameraEvents;
        private NativeCamera.StoryPlayEnvClickBlock nativeStoryClickBlock;
        private CancellationTokenSource nativeStoryCameraMove;
        private Action nativeStoryCameraEnd;
        private Vector2? nativeWorldPointerClick;

        private void CreateOpeningIslandCamera()
        {
            var settings = new HomeCameraSettingsStore(Path.Combine(
                new ProfileSlotCatalog(persistentDataPath).GetSlotDirectory(slotId), "camera-settings.json"));
            var bloom = new HomeCamera.BloomIntensityService(settings.Current, settings.Legacy, new HomeCameraDesktopDevice());
            bloom.Initialize();
            nativeWorldCameraEvents = new NativeWorldCameraEvents(bloom);
            var events = nativeWorldCameraEvents;
            nativeWorldCameraInput = new HomeCamera.InputOperationModule(new HomeCamera.IInputOperation[] {
                new HomeCamera.IgnoreUIClickOperation { EventSystemManager = events },
                new HomeCamera.GlobalZoomOperation(), new HomeCamera.GlobalDragBeginOperation(),
                new HomeCamera.GlobalDragEndOperation(), new HomeCamera.GlobalDragOperation(),
                new HomeCamera.GameObjectDragBeginOperation { EventSystemManager = events },
                new HomeCamera.GameObjectDragEndOperation { EventSystemManager = events },
                new HomeCamera.GameObjectZoomBeginOperation { EventSystemManager = events },
                new HomeCamera.GameObjectZoomOperation { EventSystemManager = events },
                new HomeCamera.GameObjectZoomEndOperation { EventSystemManager = events },
                new HomeCamera.IgnoreUIDragBeginOperation { EventSystemManager = events },
                new HomeCamera.IgnoreUIZoomBeginOperation { EventSystemManager = events }
            });
            nativeWorldCameraInput.HookOnInput<HomeCamera.OnIgnoreUIClickResult>(OnNativeWorldClick);
            this.navigation.PointerPressProvider = () => injectedPointerPressProvider != null
                ? injectedPointerPressProvider() : nativeWorldPointerClick;
            nativeStoryClickBlock = new NativeCamera.StoryPlayEnvClickBlock { InputOperationModule = nativeWorldCameraInput };
            nativeStoryClickBlock.Initialize();
            OfflineBattleWwiseRuntime.EnsureInitialized();
            var navigation = session.Definition.Navigation;
            nativeWorldCamera = new OfflineWorldCameraSession(new WorldCameraRigBindings {
                Parent = mapRoot, MapRoot = mapRoot.gameObject,
                GridOrigin = new Vector3(navigation.Origin.X, navigation.Origin.Y, navigation.Origin.Z),
                GridSize = new Vector2Int(navigation.Width, navigation.Height), StoryNodes = storyUiNodes,
                ConfigureOutput = camera => camera.cullingMask &= ~(1 << 30),
                // The currently mounted island terrain is resident in full. Native
                // partition terrain supplies its own preparation when migrated.
                PrepareInstantly = _ => Task.CompletedTask,
                Bloom = bloom, Performance = events, Windows = events, Scenes = events, Input = nativeWorldCameraInput,
                PointerPosition = () => HomeCamera.CameraPointerInput.MousePosition,
                TouchCount = () => HomeCamera.CameraPointerInput.TouchCount
            }, Camera.main);
            worldCamera = nativeWorldCamera.Rig.Camera;
        }

        private void BindOpeningIslandCamera()
        {
            if (nativeWorldCamera == null) return;
            nativeWorldCamera.BindSubjects(mainlineSharedWorld.Assemblies, mainlineSharedPlayer,
                mainlineSharedWorld.ClientCharacter, avatar);
        }

        private void TickOpeningIslandCamera()
        {
            if (nativeWorldCamera == null) return;
            bool suspended = battleController != null || storyTimelineCameraActive;
            nativeWorldCamera.SetSuspended(suspended);
            nativeWorldCameraEvents.Refresh();
            nativeWorldPointerClick = null;
            nativeWorldCameraInput.Enable = nativeWorldCamera.IsReady && !suspended;
            nativeWorldCameraInput.Update();
        }

        private void OnNativeWorldClick(HomeCamera.OnIgnoreUIClickResult result) => nativeWorldPointerClick = result.ScreenPos;

        private void DisposeOpeningIslandCamera()
        {
            CancelStoryCameraDrag();
            CancelNativeStoryCamera();
            nativeStoryClickBlock?.Reset(); nativeStoryClickBlock?.Dispose(); nativeStoryClickBlock = null;
            if (nativeWorldCameraInput != null)
            {
                nativeWorldCameraInput.Enable = false;
                nativeWorldCameraInput.UnhookOnInput<HomeCamera.OnIgnoreUIClickResult>(OnNativeWorldClick);
            }
            nativeWorldCameraEvents?.Dispose();
            if (nativeWorldCamera != null)
            {
                nativeWorldCamera.Dispose(); nativeWorldCamera = null;
                worldCamera = null;
            }
            nativeWorldCameraInput = null; nativeWorldCameraEvents = null;
        }

        private static bool StoryCameraFlag(Map10RuntimeStoryNode node, string key, bool fallback = false)
        {
            var value = JObject.Parse(node.sourceJson)[key];
            if (value == null) return fallback;
            return value.Type == JTokenType.Boolean ? (bool)value : (int)value != 0;
        }

        private void SetNativeStoryCamera(bool enter, bool force = false, int nodeId = -1)
        {
            nativeWorldCamera.StoryCamera.Apply(new NativeCamera.StoryPlayEnvStoryCameraParam
                { IsEnter = enter, IsForce = force, NodeId = nodeId });
        }

        private Vector3 NativeStoryGridToWorld(Vector2 grid)
        {
            var ground = mainlineSharedWorld.Root.Ground;
            return (Vector3)ground.GetType().GetMethod("GridToPos", new[] { typeof(float), typeof(float) })
                .Invoke(ground, new object[] { grid.x, grid.y });
        }

        private void CancelNativeStoryCamera()
        {
            nativeStoryCameraMove?.Cancel();
            nativeStoryCameraEnd?.Invoke(); nativeStoryCameraEnd = null;
            nativeStoryCameraMove = null;
        }

        private async UniTaskVoid MoveNativeStoryCamera(Map10RuntimeStory story, Map10RuntimeStoryNode node, bool unlockArea = false)
        {
            var cancellation = new CancellationTokenSource();
            nativeStoryCameraMove = cancellation;
            Action<int> resume = storyResume;
            try
            {
                var brain = nativeWorldCamera.CameraControlBrain;
                Vector2 unlockTarget = default;
                if (unlockArea)
                {
                    // Initial environment setters run before OnStart captures
                    // the view. This node owns a reference, not a force override.
                    SetNativeStoryCamera(true, nodeId: node.id);
                    nativeStoryCameraEnd = () => {
                        gridFog?.Agent.BanCloudControllerReveal(false);
                        SetNativeStoryCamera(false, nodeId: node.id);
                    };
                    unlockTarget = ResolveStoryCameraPoint(story, node);
                    unlockTarget = new Vector2((int)unlockTarget.x, (int)unlockTarget.y);
                    ValidateNativeStoryUnlockShape(node);
                }
                var motion = new StoryWorldCameraMotion(node.sourceJson, brain.GetViewPos(), brain.GetViewSize(),
                    brain.GetController<NativeCamera.WorldCameraBaseController>().DefaultViewSize,
                    grid => NativeStoryGridToWorld(unlockArea ? unlockTarget
                        : StoryNext(node, "MoveToTargetPos") == 0 ? grid : ResolveStoryCameraPoint(story, node)), unlockArea);
                if (motion.Duration > 0)
                {
                    if (unlockArea) gridFog.Agent.BanCloudControllerReveal(true);
                    else brain.EnterStoryController();
                    _ = StoryUi;
                    storyMasks.Manager.Reset(); storyMasks.Manager.SetInvisibleMask(true);
                    float elapsed = 0;
                    while (true)
                    {
                        elapsed += Time.deltaTime;
                        motion.Apply(Mathf.Min(1, elapsed / motion.Duration), point => brain.SetViewPos(point), brain.SetViewSize);
                        if (elapsed > motion.Duration) break;
                        await UniTask.NextFrame();
                        if (cancellation.IsCancellationRequested || !ReferenceEquals(resume, storyResume)) return;
                    }
                    if (unlockArea)
                        await UniTask.WaitForSeconds((float)JObject.Parse(node.sourceJson)["WaitSeconds"], cancellationToken: cancellation.Token);
                }
                else motion.Apply(1, point => brain.SetViewPos(point), brain.SetViewSize);
                if (cancellation.IsCancellationRequested || !ReferenceEquals(resume, storyResume)) return;
                if (unlockArea) ShowNativeStoryUnlock(node, unlockTarget);
                nativeStoryCameraEnd?.Invoke(); nativeStoryCameraEnd = null;
                // Clear this node's ownership before its synchronous successor
                // can start another camera node.
                if (ReferenceEquals(nativeStoryCameraMove, cancellation)) nativeStoryCameraMove = null;
                resume(StoryNext(node, "Exit"));
            }
            catch (Exception error)
            {
                if (!cancellation.IsCancellationRequested && ReferenceEquals(resume, storyResume)) HandleStoryError(error);
            }
            finally
            {
                if (ReferenceEquals(nativeStoryCameraMove, cancellation))
                {
                    nativeStoryCameraEnd?.Invoke(); nativeStoryCameraEnd = null;
                    nativeStoryCameraMove = null;
                }
                cancellation.Dispose();
            }
        }

        private sealed class NativeWorldCameraEvents : HomeCamera.ICameraWindowEvents,
            HomeCamera.ICameraSceneEvents, HomeCamera.ICameraPerformanceSetting, HomeCamera.IEventSystemManager, IDisposable
        {
            private readonly HomeCamera.IBloomIntensityService bloom;
            private HashSet<GameObject> shown = new HashSet<GameObject>();
            private readonly List<IDisposable> nativeWindowEvents = new List<IDisposable>();
            public NativeWorldCameraEvents(HomeCamera.IBloomIntensityService bloom)
            {
                this.bloom = bloom; WorldPopupWindow.DisplayStateChanged += WindowChanged;
                Zjcs.Offline.Story.NativeStoryWindowRuntime.Created += BindNativeWindows;
                if (Zjcs.Official.WindowContainers.WindowManager.Instance != null)
                    BindNativeWindows(Zjcs.Official.WindowContainers.WindowManager.Instance);
            }
            private void BindNativeWindows(Zjcs.Official.WindowContainers.WindowManager manager)
            {
                foreach (var subscription in nativeWindowEvents) subscription.Dispose();
                nativeWindowEvents.Clear();
                nativeWindowEvents.Add(manager.OnWindowOpened.Subscribe(window => OnWindowOpened?.Invoke(window)));
                nativeWindowEvents.Add(manager.OnWindowClosing.Subscribe(window => OnWindowClosing?.Invoke(window)));
                nativeWindowEvents.Add(manager.OnWindowFullScreenDisplayChanged.Subscribe(window => OnWindowFullScreenDisplayChanged?.Invoke(window)));
            }
            public bool BloomEnabled => bloom.BloomEnabled;
            public bool EventSystemValid => EventSystem.current;
            public event Action<GameObject> OnWindowOpened, OnWindowClosing, OnWindowFullScreenDisplayChanged;
            public event Action<HomeCamera.CameraSceneData> OnPreLoadScene;
            private static IEnumerable<GameObject> ShownFullScreenWindows() => FindObjectsOfType<WorldPopupWindow>()
                .Where(window => !window.HasNativeDriver && window.FullScreenDisplay && window.State == WorldPopupWindow.EState.Show && window.gameObject.activeInHierarchy)
                .Select(window => window.gameObject).Concat(ShownNativeFullScreenWindows());
            private static IEnumerable<GameObject> ShownNativeFullScreenWindows()
                => Zjcs.Official.WindowContainers.WindowManager.Instance?.Windows
                    .Where(window => window && window.FullScreenDisplay
                        && window.State == Zjcs.Official.World.Map13MiniMapWindows.PopupWindow.EState.Show && window.gameObject.activeInHierarchy)
                    .Select(window => window.gameObject) ?? Enumerable.Empty<GameObject>();
            public bool HasShownFullScreenWindow() => ShownFullScreenWindows().Any();
            private void WindowChanged(WorldPopupWindow window)
            {
                if (window.State == WorldPopupWindow.EState.Show) OnWindowOpened?.Invoke(window.gameObject);
                else if (window.State == WorldPopupWindow.EState.Hiding || window.State == WorldPopupWindow.EState.Hide)
                    OnWindowClosing?.Invoke(window.gameObject);
                else OnWindowFullScreenDisplayChanged?.Invoke(window.gameObject);
            }
            public void Dispose()
            {
                WorldPopupWindow.DisplayStateChanged -= WindowChanged;
                Zjcs.Offline.Story.NativeStoryWindowRuntime.Created -= BindNativeWindows;
                foreach (var subscription in nativeWindowEvents) subscription.Dispose();
                nativeWindowEvents.Clear();
            }
            public void Refresh()
            {
                var next = new HashSet<GameObject>(ShownFullScreenWindows());
                foreach (var window in next.Except(shown)) { OnWindowOpened?.Invoke(window); OnWindowFullScreenDisplayChanged?.Invoke(window); }
                foreach (var window in shown.Except(next)) { OnWindowClosing?.Invoke(window); OnWindowFullScreenDisplayChanged?.Invoke(window); }
                shown = next;
            }
            public void EnterBattle() => OnPreLoadScene?.Invoke(new HomeCamera.CameraSceneData { SceneType = HomeCamera.SceneType.Fight });
            public bool TryGetFirstRaycastResult(Vector2 point, out RaycastResult result)
            {
                var hits = new List<RaycastResult>();
                EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = point }, hits);
                result = hits.Count > 0 ? hits[0] : default; return hits.Count > 0;
            }
        }
    }
}
