using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Cinemachine;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Official.StoryNodes;
using Native = Zjcs.Official.World.NativeCamera;
using Home = Zjcs.Official.HomeCamera;
using Zjcs.Presentation.World;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.Progression;

[InitializeOnLoad]
public static class CurrentWorldCameraValidation
{
    [Serializable] sealed class Map { public Navigation Navigation; }
    [Serializable] sealed class Navigation { public Position Origin; public int Width, Height; }
    [Serializable] sealed class Position { public float X, Y, Z; }
    const string Active = "Zjcs.CurrentWorldCameraValidation.Active";
    static CurrentWorldCameraValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Isolated original world-camera validation").AddComponent<Runner>();
        };
    }
    public static void Run() { SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode(); }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static void Near(float value, float expected, string message, float tolerance = .001f) => Require(Mathf.Abs(value - expected) < tolerance, message + ": " + value + " != " + expected);

    public sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            var steps = Check();
            while (true)
            {
                bool more;
                try { more = steps.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return steps.Current;
            }
            Debug.Log("CURRENT_WORLD_CAMERA_RUNTIME_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }

        IEnumerator Check()
        {
            Require(!AkSoundEngine.IsInitialized(), "Validation process owns its isolated audio engine");
            var settings = Resources.Load<AkWwiseInitializationSettings>("Combat/Wwise/AkWwiseInitializationSettings");
            Require(settings, "Original Wwise initialization settings are bound");
            using (var native = AkWwiseInitializationSettings.ActivePlatformSettings.AkInitializationSettings)
                Require(AkSoundEngine.Init(native) == AKRESULT.AK_Success, "Initialize the isolated Wwise engine");
            Require(AkSoundEngine.SetOutputVolume(0, 0) == AKRESULT.AK_Success, "Mute only the isolated validation process");
            var host = new GameObject("Map10 camera validation scope");
            var navigation = JsonUtility.FromJson<Map>(Resources.Load<TextAsset>("WorldCameraValidation/map10").text).Navigation;
            Vector3 origin = new Vector3(navigation.Origin.X, navigation.Origin.Y, navigation.Origin.Z);
            var character = new Character { GameObject = new GameObject("Original camera character binding") };
            character.GameObject.transform.SetParent(host.transform); character.GameObject.transform.position = origin + new Vector3(23, 22, 0);
            var catalog = Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog");
            using var world = new MainlineSharedWorld(catalog, 10, 20);
            var load = world.LoadClient(_ => 1, 21); while (load.MoveNext()) yield return load.Current;
            var save = new OfflineMainlineSave();
            save.Player.CharacterCreated = true; save.Player.CharacterName = "Isolated camera player";
            save.Player.Level = 1; save.Player.SubRank = 1; save.Player.InitialWeaponType = 201;
            save.Player.Wardrobe.Sex = 1; save.Player.Wardrobe.Profession = 1;
            save.Player.ProfessionLevels.Add(new OfflineProfessionLevel { Profession = 1, Level = 1 });
            var raw = ((System.Collections.IDictionary)NativeMap14SharedPrefabs.Get(world.Data.Placement, "MaxRegionProgressDict"))
                .Keys.Cast<int>().ToDictionary(region => region, _ => 0);
            save.World.Maps.Add(new OfflineMapProgress { MapClassId = 10,
                Regions = raw.Keys.Select(region => new OfflineRegionProgress { Region = region }).ToList() });
            var originalPlayer = MainlineSharedPlayerProjection.Create(world, save, 731, _ => raw);
            world.StartClient(originalPlayer, 23, 22);
            using var subjects = new SharedWorldCameraSubjects(world.Assemblies, originalPlayer);
            var player = new Player(world, originalPlayer, subjects);
            var bloom = new Home.BloomIntensityService(new Memory<Home.BloomIntensitySettingState>(new Home.BloomIntensitySettingState()),
                new Memory<Home.PerformanceSettingState>(new Home.PerformanceSettingState()), new Device());
            using var input = new Pointer();
            var events = new Events(bloom); var nodes = new StoryNodeRegisterMgr();
            Native.CameraControlBrain registered = null; int preparations = 0;
            TaskCompletionSource<bool> prepareGate = null;
            var rig = new OfflineWorldCameraRig(new WorldCameraRigBindings
            {
                Parent = host.transform, MapRoot = host, GridOrigin = origin, GridSize = new Vector2Int(navigation.Width, navigation.Height),
                Characters = subjects, Player = subjects, StoryNodes = nodes,
                PrepareInstantly = _ => { preparations++; return prepareGate == null ? Task.CompletedTask : prepareGate.Task; },
                ControlBrainChanged = brain => registered = brain,
                Bloom = bloom, Performance = events, Windows = events, Scenes = events,
                Input = input.Module,
                PointerPosition = () => Home.CameraPointerInput.MousePosition, TouchCount = () => Home.CameraPointerInput.TouchCount
            });
            var actual = rig.Root.GetComponentsInChildren<MonoBehaviour>(true);
            Require(actual.Length == 24 && actual.All(component => component), "Complete original prefab retains all 24 scripts without missing bindings");
            Require(rig.Root.GetComponentsInChildren<Transform>(true).Length == 10, "Preserve every original camera hierarchy object");
            var output = new RenderTexture(608, 1080, 24); output.Create(); rig.Camera.targetTexture = output;
            var terrain = new GameObject("Existing official island terrain").AddComponent<OfficialMap10TerrainView>();
            terrain.Initialize(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Official/World/Map/10/map10.geom.bytes"));
            yield return null; yield return null;
            Require(rig.Brain.CameraController == null, "The original camera waits for the actual character display");
            subjects.BindCharacter(world.ClientCharacter, character.GameObject);
            yield return null;
            Require(registered == rig.Brain && rig.Services.ControlBrain == rig.Brain, "Original initializer registers its actual camera brain");
            Require(rig.Brain.CameraController is Native.WorldCameraDragController, "Original None mode falls back to free camera");
            Require(player.Listeners == 1 && SubjectListeners(subjects, "OnMeMapControllerUpdated") == 1,
                "Original initializer subscribes once to its player and character scope");
            Require(!subjects.MyMeUiCharacter.IsTeamMember, "A fresh original action agent has no team-member action");
            var agent = world.ClientCharacter.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(world.ClientCharacter, new object[] { world.Assemblies.CommonType("ActionAgentComponent") });
            var actions = (System.Collections.IDictionary)NativeMap14SharedPrefabs.Get(agent, "ActionDatas");
            var actionId = Activator.CreateInstance(world.Assemblies.CommonType("EcEntityIdentifier"), 999L, 1);
            var action = Activator.CreateInstance(world.Assemblies.CommonType("ActionRuntimeData"));
            NativeMap14SharedPrefabs.Set(action, "EntityId", actionId);
            NativeMap14SharedPrefabs.Set(action, "Type", Enum.Parse(world.Assemblies.CommonType("ActionType"), "TeamMember"));
            actions.Add(actionId, action);
            Require(subjects.MyMeUiCharacter.IsTeamMember, "Team membership queries the actual original action agent");
            subjects.BindCharacter(null, null); subjects.BindCharacter(world.ClientCharacter, character.GameObject);
            Require(rig.Brain.CameraController is Native.WorldCameraFollowController, "An original team-member action selects the forced follow controller");
            actions.Remove(actionId);
            subjects.BindCharacter(null, null); subjects.BindCharacter(world.ClientCharacter, character.GameObject);
            Require(rig.Brain.CameraController is Native.WorldCameraDragController, "Rebinding restores the original player's camera mode");
            Require(events.Windows == 3 && events.Scenes == 1, "Current camera observes open, close, full-screen changes and scene boundaries");
            int originalMask = rig.Camera.cullingMask;
            var firstWindow = new GameObject("Full screen A"); var secondWindow = new GameObject("Full screen B");
            events.Open(firstWindow); events.Open(firstWindow); events.Open(secondWindow);
            Require(rig.Camera.cullingMask != originalMask, "Actual full-screen windows pause the camera");
            events.Close(firstWindow); Require(rig.Camera.cullingMask != originalMask, "Repeated notifications do not replace the actual remaining full-screen window");
            events.FullScreen(secondWindow, false); Require(rig.Camera.cullingMask == originalMask, "Changing full-screen display restores camera without closing the window");
            events.FullScreen(secondWindow, true); Require(rig.Camera.cullingMask != originalMask, "Changing back to full screen pauses camera");
            secondWindow.SetActive(false); events.FullScreen(secondWindow, true);
            Require(rig.Camera.cullingMask == originalMask, "Inactive windows do not count as shown");
            events.Close(secondWindow);
            var culler = rig.Root.GetComponentInChildren<Home.CameraSceneLayerCuller>(true);
            var owner = culler.TakeOverCameraAttrs("Original world camera validation");
            events.Open(firstWindow);
            Require(rig.Camera.cullingMask == originalMask, "An active camera attribute owner defers culling changes");
            owner.Dispose(); Require(rig.Camera.cullingMask != originalMask, "Releasing camera ownership applies the pending full-screen mask");
            events.Close(firstWindow); Require(rig.Camera.cullingMask == originalMask, "Closing the remaining window restores owned camera attributes");
            events.Open(firstWindow); events.Scene(Home.SceneType.Fight);
            Require(rig.Camera.cullingMask == originalMask, "Original battle transition clears camera culling");
            events.Close(firstWindow); Destroy(firstWindow); Destroy(secondWindow);
            var listener = rig.Root.GetComponentInChildren<AkAudioListener>(true);
            Require(listener && AkAudioListener.DefaultListeners.ListenerList.Contains(listener), "Original camera registers its Wwise default listener");
            var audioFollow = rig.Root.GetComponentInChildren<Native.AudioListenerFollowZ>(true);
            player.Set(Native.WorldCameraMode.Follow); yield return null;
            Require(rig.Brain.CameraController is Native.WorldCameraFollowController, "Player mode event selects the original follow controller");
            character.GameObject.transform.position += new Vector3(2, 1, 0); yield return null; yield return null;
            Near(rig.Brain.GetViewPos().x, character.GameObject.transform.position.x, "Original follow reads the actual bound character");
            Near(audioFollow.transform.position.z, audioFollow.FollowTarget.position.y + audioFollow.OffsetZ, "Current position notification updates the original listener depth");
            player.Set(Native.WorldCameraMode.Ahead); yield return null;
            Require(rig.Brain.CameraController is Native.WorldCameraLookAheadController, "Original ahead mode is retained");
            player.Set(Native.WorldCameraMode.Complex); yield return null;
            Require(rig.Brain.CameraController is Native.WorldCameraComplexController, "Original complex mode is retained");
            var inputChecks = CheckInput(rig, input, player);
            while (inputChecks.MoveNext()) yield return inputChecks.Current;
            player.Set(Native.WorldCameraMode.Complex); yield return null;
            rig.Brain.EnterStoryController();
            Require(rig.Brain.CameraController is Native.CameraStoryController && !rig.Brain.MonoProxy.DragController.enabled, "Story controller owns drag state");
            rig.Brain.SetViewSize(100); Near(rig.Brain.GetViewSize(), 30, "Original story controller applies its configured view limit");
            rig.Brain.SetViewSize(7);
            Vector3 before = rig.Brain.GetViewPos(); int previous = preparations;
            prepareGate = new TaskCompletionSource<bool>();
            rig.Brain.SetViewPos(before + new Vector3(20, 0, 0));
            Require(preparations == previous + 1 && rig.Brain.GetViewPos() == before, "Abrupt original story motion waits for real map preparation");
            prepareGate.SetResult(true); yield return null; prepareGate = null;
            Near(rig.Brain.GetViewPos().x, before.x + 20, "Prepared story camera move resumes");
            rig.Brain.SetViewPos(character.GameObject.transform.position, true);
            yield return null; yield return null;
            rig.Camera.GetComponent<CinemachineBrain>().ManualUpdate();
            rig.Camera.Render();
            var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false); RenderTexture.active = output;
            pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "current-world-camera.png"), pixels.EncodeToPNG());
            rig.Brain.ExitStoryController();
            Require(rig.Brain.CameraController is Native.WorldCameraComplexController, "Leaving story restores the previous original mode");
            var service = rig.Services;
            rig.Camera.targetTexture = null; RenderTexture.active = null;
            rig.Dispose(); yield return null; yield return null;
            int received = 0;
            service.Input.HookOnInput<Native.OnGlobalDragResult>(_ => received++);
            input.Press(); input.Module.Update(); input.down = false; input.Module.Update();
            input.position.x += 20; input.Module.Update(); input.position.x += 30; input.Module.Update();
            Require(received == 0, "Disposed camera releases the shared input source without stopping its owner");
            Require(input.Module.Enable, "Camera disposal preserves the shared input module state");
            Require(registered == null && service.ControlBrain == null && player.Listeners == 0 && SubjectListeners(subjects, "OnMeMapControllerUpdated") == 0,
                "Destroying the original hierarchy releases brain, character and player subscriptions");
            Require(events.Windows == 0 && events.Scenes == 0 && !AkAudioListener.DefaultListeners.ListenerList.Contains(listener),
                "Camera disposal releases render boundaries and the native audio listener");
            int notifications = 0;
            subjects.OnWorldCameraModeChange += _ => notifications++;
            subjects.Dispose(); player.Set(Native.WorldCameraMode.Ahead);
            Require(notifications == 0, "Disposed subjects unsubscribe from the actual original player's mode event");
            var sessionChecks = CheckSession(world, originalPlayer, character.GameObject, input, bloom, events, nodes, origin);
            while (sessionChecks.MoveNext()) yield return sessionChecks.Current;
            output.Release(); Destroy(output); Destroy(pixels); Destroy(terrain.gameObject); Destroy(host);
            AkSoundEngine.Term();
        }

        IEnumerator CheckSession(MainlineSharedWorld world, object player, GameObject display, Pointer input,
            Home.IBloomIntensityService bloom, Events events, StoryNodeRegisterMgr nodes, Vector3 origin)
        {
            var previousObject = new GameObject("Borrowed entry output", typeof(Camera), typeof(CinemachineBrain), typeof(AudioListener));
            var previous = previousObject.GetComponent<Camera>(); previous.tag = "MainCamera";
            previous.transform.position = new Vector3(12, 34, -56); previous.orthographicSize = 13;
            var oldListener = previousObject.AddComponent<AkAudioListener>();
            var scope = new OfflineWorldCameraSession(new WorldCameraRigBindings {
                Parent = display.transform.parent, MapRoot = display.transform.parent.gameObject,
                GridOrigin = origin, GridSize = new Vector2Int(60, 60), StoryNodes = nodes,
                PrepareInstantly = _ => Task.CompletedTask, Bloom = bloom, Performance = events,
                Windows = events, Scenes = events, Input = input.Module,
                PointerPosition = () => Home.CameraPointerInput.MousePosition, TouchCount = () => Home.CameraPointerInput.TouchCount
            }, previous);
            yield return null; yield return null;
            Require(!scope.IsReady && scope.CameraControlBrain != null,
                "Mounted production camera waits for the asynchronous original subjects");
            Require(!previous.enabled && !previous.GetComponent<CinemachineBrain>().enabled && !oldListener.enabled,
                "The camera session takes over the previous output and native listener");
            scope.BindSubjects(world.Assemblies, player, world.ClientCharacter, display);
            Require(scope.IsReady && scope.CameraControlBrain.CameraController is Native.WorldCameraLookAheadController,
                "Production session initializes from the real original player's mode");
            var environment = scope.StoryCamera;
            environment.Apply(new Native.StoryPlayEnvStoryCameraParam { IsEnter = true, IsForce = true });
            Require(scope.CameraControlBrain.CameraController is Native.CameraStoryController,
                "Original force entry selects story camera");
            Near(environment.EnterStoryCameraViewSize, scope.CameraControlBrain.GetViewSize(), "Environment records the actual entering lens");
            environment.Apply(new Native.StoryPlayEnvStoryCameraParam { IsForce = true, IsEnter = false });
            Require(scope.CameraControlBrain.CameraController is Native.WorldCameraLookAheadController,
                "Original force exit restores the previous camera controller");
            environment.Apply(new Native.StoryPlayEnvStoryCameraParam { NodeId = -1, IsEnter = true });
            environment.Apply(new Native.StoryPlayEnvStoryCameraParam { NodeId = -1, IsEnter = false });
            Require(scope.CameraControlBrain.CameraController is Native.CameraStoryController,
                "Removing the original drag reference retains the source's default story mode");
            environment.Reset();
            Require(scope.CameraControlBrain.CameraController is Native.WorldCameraLookAheadController,
                "Environment reset restores the original world mode");
            scope.SetBattlePresentation(true, true);
            Require(!scope.Rig.Camera.enabled && !scope.Rig.Brain.enabled
                && !scope.Rig.Camera.GetComponent<CinemachineBrain>().enabled
                && scope.Rig.Root.GetComponentsInChildren<AkAudioListener>(true).All(listener => !listener.enabled),
                "A battle with its own output suspends the world render, controller and native listener");
            scope.SetBattlePresentation(true, false);
            Vector3 borrowedView = new Vector3(9, 8, -20);
            scope.Rig.Camera.transform.position = borrowedView;
            yield return null; yield return null;
            Require(scope.Rig.Camera.enabled && !scope.Rig.Camera.GetComponent<CinemachineBrain>().enabled
                && scope.Rig.Camera.transform.position == borrowedView,
                "A battle borrowing the world output retains its actual view across rendered frames");
            scope.SetBattlePresentation(false, false);
            Require(scope.Rig.Camera.enabled && scope.Rig.Brain.enabled
                && scope.Rig.Camera.GetComponent<CinemachineBrain>().enabled
                && scope.Rig.Root.GetComponentsInChildren<AkAudioListener>(true).All(listener => listener.enabled),
                "Battle return restores the world presentation");
            var blocker = new Native.StoryPlayEnvClickBlock { InputOperationModule = input.Module };
            long other = input.Module.Block(Home.InputOperationLayer.GameObjectInput);
            blocker.Apply(true); blocker.Apply(true);
            Require(blocker.InputBlockRequestDict.Count == 1, "Repeated original click block owns one input-layer request");
            blocker.Reset();
            var requests = (System.Collections.IDictionary)input.Module.GetType().GetField("mBlockSignatures",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(input.Module);
            var remaining = (System.Collections.Generic.HashSet<long>)requests[Home.InputOperationLayer.GameObjectInput.GetHashCode()];
            Require(remaining.SetEquals(new[] { other }), "Story cleanup preserves other owners' input blocks");
            input.Module.Unblock(other);
            scope.Dispose(); yield return null; yield return null;
            Require(previous.enabled && previous.GetComponent<CinemachineBrain>().enabled && oldListener.enabled,
                "Leaving the production session restores the borrowed output and native listener");
            Require(previous.transform.position == new Vector3(12, 34, -56) && previous.orthographicSize == 13,
                "The borrowed entry camera's view is preserved");
            Destroy(previousObject); yield return null;
        }

        IEnumerator CheckInput(OfflineWorldCameraRig rig, Pointer input, Player player)
        {
            Require(Camera.main == rig.Camera, "Object-input raycasts use the real recovered main camera");
            var surface = new GameObject("Isolated object-input raycast target");
            surface.transform.position = new Vector3(0, 0, -1);
            surface.AddComponent<BoxCollider>().size = new Vector3(200, 200, .1f);
            Physics.SyncTransforms();
            player.Set(Native.WorldCameraMode.Free); yield return null; yield return null;
            int began = 0, ended = 0, zoomed = 0;
            rig.Services.Input.HookOnInput<Native.OnIgnoreUIDragBeginResult>(_ => began++);
            rig.Services.Input.HookOnInput<Native.OnGameObjectDragEndResult>(result => {
                Require(result.Value.Target == surface, "Object-drag end preserves its real physics target"); ended++;
            });
            rig.Services.Input.HookOnInput<Native.OnGameObjectZoomResult>(result => {
                Require(result.Target == surface, "Object zoom preserves its real physics target"); zoomed++;
            });
            Vector3 original = rig.Brain.GetViewPos();
            input.Press(); input.Module.Update(); yield return null;
            input.down = false; input.Module.Update(); yield return null;
            input.position.x += 19; input.Module.Update(); yield return null;
            Require(began == 0 && rig.Brain.GetViewPos() == original, "Nineteen pixels do not start the original map drag");
            input.position.x += 1; input.Module.Update(); yield return null;
            Require(began == 1, "Original map drag begins at twenty pixels");
            input.position.x += 40; input.Module.Update(); yield return null; yield return null;
            Require(rig.Brain.GetViewPos().x < original.x, "Original pointer recognition moves the actual native map camera");
            input.held = false; input.Module.Update(); yield return null;
            Require(ended == 1, "Original object drag ends on release");
            // Reset the controller to discard momentum before testing UI and locks.
            player.Set(Native.WorldCameraMode.Follow); yield return null;
            player.Set(Native.WorldCameraMode.Free); yield return null;
            var canvas = new GameObject("Input coverage canvas", typeof(RectTransform), typeof(Canvas), typeof(GraphicRaycaster));
            canvas.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            var cover = new GameObject("Actual raycast-blocking UI", typeof(RectTransform), typeof(Image));
            cover.transform.SetParent(canvas.transform, false);
            var rect = (RectTransform)cover.transform;
            rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = rect.offsetMax = Vector2.zero;
            yield return null; Canvas.ForceUpdateCanvases();
            input.Press();
            Require(input.TryGetFirstRaycastResult(input.position, out var hit) && hit.gameObject == cover, "Actual UI covers the drag origin");
            original = rig.Brain.GetViewPos(); int previousBegan = began;
            input.Module.Update(); input.down = false; input.Module.Update();
            input.position.x += 20; input.Module.Update(); input.position.x += 40; input.Module.Update();
            yield return null;
            Require(began == previousBegan && rig.Brain.GetViewPos() == original, "A real UI raycast prevents native map movement");
            input.held = false; input.Module.Update();
            cover.SetActive(false); Canvas.ForceUpdateCanvases();
            rig.Brain.EnterStoryController();
            original = rig.Brain.GetViewPos();
            input.Press(); input.Module.Update(); input.down = false; input.Module.Update();
            input.position.x += 20; input.Module.Update(); input.position.x += 40; input.Module.Update();
            yield return null;
            Require(rig.Brain.GetViewPos() == original, "Story control prevents native pointer drag");
            input.held = false; input.Module.Update(); rig.Brain.ExitStoryController(); yield return null;
            float originalSize = rig.Brain.GetViewSize();
            float middle = Screen.width * .5f, vertical = Screen.height * .5f;
            input.touches = new[] {
                new Touch { position = new Vector2(middle - 60, vertical), deltaPosition = new Vector2(-10, 0), phase = TouchPhase.Moved },
                new Touch { position = new Vector2(middle + 60, vertical), deltaPosition = new Vector2(10, 0), phase = TouchPhase.Stationary }
            };
            input.Module.Update();
            Require(zoomed == 1 && rig.Brain.GetViewSize() < originalSize, "Original pinch recognition changes the native camera lens");
            input.touches = Array.Empty<Touch>(); input.Module.Update();
            Destroy(canvas); Destroy(surface); yield return null;
        }
    }

    sealed class Pointer : Home.IEventSystemManager, IDisposable
    {
        readonly Func<int, bool> oldDown = Home.CameraPointerInput.MouseButtonDown, oldHeld = Home.CameraPointerInput.MouseButton;
        readonly Func<Vector3> oldPosition = Home.CameraPointerInput.Position;
        readonly Func<int> oldTouches = Home.CameraPointerInput.Touches;
        readonly Func<int, Touch> oldTouch = Home.CameraPointerInput.Touch;
        readonly GameObject events;
        public bool down, held;
        public Vector3 position;
        public Touch[] touches = Array.Empty<Touch>();
        public Home.InputOperationModule Module { get; }
        public Pointer()
        {
            events = new GameObject("Isolated camera input event system", typeof(EventSystem));
            Home.CameraPointerInput.MouseButtonDown = button => button == 0 && down;
            Home.CameraPointerInput.MouseButton = button => button == 0 && held;
            Home.CameraPointerInput.Position = () => position;
            Home.CameraPointerInput.Touches = () => touches.Length;
            Home.CameraPointerInput.Touch = index => touches[index];
            Module = new Home.InputOperationModule(new Home.IInputOperation[] {
                new Home.GlobalZoomOperation(), new Home.GlobalDragEndOperation(), new Home.GlobalDragOperation(),
                new Home.GameObjectDragBeginOperation { EventSystemManager = this },
                new Home.GameObjectDragEndOperation { EventSystemManager = this },
                new Home.GameObjectZoomBeginOperation { EventSystemManager = this },
                new Home.GameObjectZoomOperation { EventSystemManager = this },
                new Home.GameObjectZoomEndOperation { EventSystemManager = this },
                new Home.IgnoreUIDragBeginOperation { EventSystemManager = this },
                new Home.IgnoreUIZoomBeginOperation { EventSystemManager = this }
            }) { Enable = true };
        }
        public void Press() { down = held = true; position = new Vector3(Screen.width * .5f, Screen.height * .5f); }
        public bool EventSystemValid => EventSystem.current;
        public bool TryGetFirstRaycastResult(Vector2 point, out RaycastResult result)
        {
            var hits = new System.Collections.Generic.List<RaycastResult>();
            EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = point }, hits);
            result = hits.Count > 0 ? hits[0] : default; return hits.Count > 0;
        }
        public void Dispose()
        {
            Module.Enable = false;
            Home.CameraPointerInput.MouseButtonDown = oldDown; Home.CameraPointerInput.MouseButton = oldHeld;
            Home.CameraPointerInput.Position = oldPosition; Home.CameraPointerInput.Touches = oldTouches; Home.CameraPointerInput.Touch = oldTouch;
            UnityEngine.Object.Destroy(events);
        }
    }

    static int SubjectListeners(SharedWorldCameraSubjects subjects, string name)
        => ((Delegate)subjects.GetType().GetField(name, System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
            .GetValue(subjects))?.GetInvocationList().Length ?? 0;
    sealed class Character { public GameObject GameObject; }
    sealed class Player
    {
        readonly MainlineSharedWorld world;
        readonly object original;
        readonly SharedWorldCameraSubjects subjects;
        public Player(MainlineSharedWorld world, object original, SharedWorldCameraSubjects subjects)
        { this.world = world; this.original = original; this.subjects = subjects; }
        public int Listeners => SubjectListeners(subjects, "OnWorldCameraModeChange");
        public void Set(Native.WorldCameraMode mode) => original.GetType().GetMethod("ChangeWorldCameraMode")
            .Invoke(original, new[] { Enum.ToObject(world.Assemblies.CommonType("WorldCameraMode"), (int)mode) });
    }
    sealed class Memory<T> : Home.IPersistentState<T>
    { public T State { get; } public Memory(T value) { State = value; } public Task WriteStateAsync() => Task.CompletedTask; }
    sealed class Device : Home.IDevice { public Home.PerformanceLevel GetPerformanceLevel() => Home.PerformanceLevel.Medium; }
    sealed class Events : Home.ICameraWindowEvents, Home.ICameraSceneEvents, Home.ICameraPerformanceSetting
    {
        readonly Home.IBloomIntensityService bloom;
        public Events(Home.IBloomIntensityService bloom) { this.bloom = bloom; }
        public bool BloomEnabled => bloom.BloomEnabled;
        public int Windows, Scenes;
        readonly System.Collections.Generic.Dictionary<GameObject, bool> shown = new System.Collections.Generic.Dictionary<GameObject, bool>();
        event Action<GameObject> opened, closing, fullScreen;
        event Action<Home.CameraSceneData> scene;
        public event Action<GameObject> OnWindowOpened { add { Windows++; opened += value; } remove { Windows--; opened -= value; } }
        public event Action<GameObject> OnWindowClosing { add { Windows++; closing += value; } remove { Windows--; closing -= value; } }
        public event Action<GameObject> OnWindowFullScreenDisplayChanged { add { Windows++; fullScreen += value; } remove { Windows--; fullScreen -= value; } }
        public event Action<Home.CameraSceneData> OnPreLoadScene { add { Scenes++; scene += value; } remove { Scenes--; scene -= value; } }
        public bool TryGetPopup(GameObject go, out Home.ICameraPopup popup) { popup = null; return false; }
        public bool HasShownFullScreenWindow() => shown.Any(pair => pair.Value && pair.Key && pair.Key.activeInHierarchy);
        public void Open(GameObject go) { shown[go] = true; opened?.Invoke(go); }
        public void Close(GameObject go) { shown.Remove(go); closing?.Invoke(go); }
        public void FullScreen(GameObject go, bool value) { shown[go] = value; fullScreen?.Invoke(go); }
        public void Scene(Home.SceneType type) => scene?.Invoke(new Home.CameraSceneData { SceneType = type });
    }
}
