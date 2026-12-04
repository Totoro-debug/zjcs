using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Cinemachine;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Official.StoryNodes;
using Native = Zjcs.Official.World.NativeCamera;
using Home = Zjcs.Official.HomeCamera;
using Zjcs.Presentation.World;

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
            var characters = new Characters(character); var player = new Player();
            var bloom = new Home.BloomIntensityService(new Memory<Home.BloomIntensitySettingState>(new Home.BloomIntensitySettingState()),
                new Memory<Home.PerformanceSettingState>(new Home.PerformanceSettingState()), new Device());
            var events = new Events(bloom); var nodes = new StoryNodeRegisterMgr();
            Native.CameraControlBrain registered = null; int preparations = 0;
            TaskCompletionSource<bool> prepareGate = null;
            var rig = new OfflineWorldCameraRig(new WorldCameraRigBindings
            {
                Parent = host.transform, MapRoot = host, GridOrigin = origin, GridSize = new Vector2Int(navigation.Width, navigation.Height),
                Characters = characters, Player = player, StoryNodes = nodes,
                PrepareInstantly = _ => { preparations++; return prepareGate == null ? Task.CompletedTask : prepareGate.Task; },
                ControlBrainChanged = brain => registered = brain,
                Bloom = bloom, Performance = events, Windows = events, Scenes = events,
                PointerPosition = () => Vector3.zero, TouchCount = () => 0
            });
            var actual = rig.Root.GetComponentsInChildren<MonoBehaviour>(true);
            Require(actual.Length == 24 && actual.All(component => component), "Complete original prefab retains all 24 scripts without missing bindings");
            Require(rig.Root.GetComponentsInChildren<Transform>(true).Length == 10, "Preserve every original camera hierarchy object");
            var output = new RenderTexture(608, 1080, 24); output.Create(); rig.Camera.targetTexture = output;
            var terrain = new GameObject("Existing official island terrain").AddComponent<OfficialMap10TerrainView>();
            terrain.Initialize(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Official/World/Map/10/map10.geom.bytes"));
            yield return null; yield return null;
            Require(registered == rig.Brain && rig.Services.ControlBrain == rig.Brain, "Original initializer registers its actual camera brain");
            Require(rig.Brain.CameraController is Native.WorldCameraDragController, "Original None mode falls back to free camera");
            Require(player.Listeners == 1 && characters.Listeners == 1, "Original initializer subscribes once to its player and character scope");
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
            Require(registered == null && service.ControlBrain == null && player.Listeners == 0 && characters.Listeners == 0,
                "Destroying the original hierarchy releases brain, character and player subscriptions");
            Require(events.Windows == 0 && events.Scenes == 0 && !AkAudioListener.DefaultListeners.ListenerList.Contains(listener),
                "Camera disposal releases render boundaries and the native audio listener");
            output.Release(); Destroy(output); Destroy(pixels); Destroy(terrain.gameObject); Destroy(host);
            AkSoundEngine.Term();
        }
    }

    sealed class Character : Native.ICameraMapCharacter
    { public GameObject GameObject { get; set; } public bool IsTeamMember => false; }
    sealed class Characters : Native.ICameraMapCharacters
    {
        public Native.ICameraMapCharacter MyMeUiCharacter { get; }
        public int Listeners;
        event Action<Native.ICameraMapCharacter, Native.ICameraMapCharacter> changed;
        public Characters(Character character) { MyMeUiCharacter = character; }
        public event Action<Native.ICameraMapCharacter, Native.ICameraMapCharacter> OnMeMapControllerUpdated
        { add { Listeners++; changed += value; } remove { Listeners--; changed -= value; } }
    }
    sealed class Player : Native.IWorldCameraPlayer
    {
        public Native.WorldCameraMode WorldCameraMode { get; private set; }
        public int Listeners;
        event Action<Native.WorldCameraMode> changed;
        public event Action<Native.WorldCameraMode> OnWorldCameraModeChange
        { add { Listeners++; changed += value; } remove { Listeners--; changed -= value; } }
        public void Set(Native.WorldCameraMode mode) { WorldCameraMode = mode; changed?.Invoke(mode); }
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
