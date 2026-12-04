using System;
using System.Collections;
using System.IO;
using System.Reflection;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.State;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Presentation.CharacterCreation;
using Zjcs.Presentation.World;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.World.MapGridVisibility;
using Zjcs.Official.World.NativeTerrain.Common;
using HomeInput = Zjcs.Official.HomeCamera.CameraPointerInput;

[InitializeOnLoad]
public static class OpeningIslandEntryValidation
{
    const string Active = "Zjcs.OpeningIslandEntryValidation.Active";
    static OpeningIslandEntryValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Isolated opening island entry").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned island validation project.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static object Read(object owner, string name) => owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }

    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            HomeInput.MouseButtonDown = _ => false; HomeInput.MouseButton = _ => false; HomeInput.MouseButtonUp = _ => false;
            HomeInput.Position = () => Vector3.zero; HomeInput.Touches = () => 0;
            Application.logMessageReceived += Observe;
            var check = Check();
            while (true)
            {
                bool more;
                try { more = check.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return check.Current;
            }
            Application.logMessageReceived -= Observe;
            Debug.Log("OPENING_ISLAND_ENTRY_RUNTIME_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            Debug.Log("Opening island: creating isolated character");
            string saves = Path.Combine(work, "opening-island-profiles-" + Guid.NewGuid().ToString("N"));
            var creation = CharacterCreationOfflineService.OpenDefault(saves);
            string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "初始岛验证";
            Require(creation.TryCreateCharacter(slot, draft, out string error), error);
            Require(creation.TrySetInitialWeapon(slot, 201, out error), error);
            var previous = new GameObject("Retained entry camera", typeof(Camera), typeof(AudioListener)).GetComponent<Camera>();
            previous.tag = "MainCamera"; previous.orthographic = true; previous.orthographicSize = 11;
            previous.transform.position = new Vector3(3, 4, -20);
            var canvasObject = new GameObject("Entry host canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasObject.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            new GameObject("Isolated pointer events", typeof(EventSystem));
            for (int visit = 0; visit < 2; visit++)
            {
                var model = CharacterCreationNativeModelFactory.CreateWorldModel(slot, saves, out string name);
                Debug.Log("Opening island: formal Begin " + visit);
                var runtime = new GameObject("Production island entry " + visit).AddComponent<OfficialMainlineMapRuntime>();
                runtime.KeyDownProvider = _ => false;
                runtime.MapMusicVolume = runtime.MapVoiceVolume = () => 0;
                runtime.Begin(10, slot, saves, canvas.transform, model, name, null);
                Read(runtime, "navigation").GetType().GetProperty("PointerPressProvider").SetValue(Read(runtime, "navigation"),
                    (Func<Vector2?>)(() => null));
                var scope = (OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera");
                Require(scope != null && !previous.enabled, "Formal Begin mounts the recovered camera and takes over the entry output");
                float deadline = Time.realtimeSinceStartup + 120;
                while (!scope.IsReady)
                {
                    Require(failure == null, "Original entry logged an error: " + failure);
                    Require(Time.realtimeSinceStartup < deadline, "Original island subjects did not finish loading");
                    yield return null;
                }
                yield return null; yield return null;
                Debug.Log("Opening island: native subjects ready " + visit);
                Require(failure == null, "Original entry logged an error: " + failure);
                Require(scope.CameraControlBrain.CameraController != null && model.GetComponentsInChildren<Renderer>().Length > 0,
                    "Formal entry binds the original controller and actual authored character model");
                int mask = scope.Rig.Camera.cullingMask;
                var popup = new GameObject("Original full-screen window state", typeof(Animator), typeof(CanvasGroup)).AddComponent<WorldPopupWindow>();
                JsonUtility.FromJsonOverwrite("{\"mFullScreen\":true}", popup);
                popup.Show();
                Require(scope.Rig.Camera.cullingMask != mask, "A shown native full-screen window immediately suppresses world rendering");
                popup.Hide(null);
                Require(scope.Rig.Camera.cullingMask == mask, "Native window closing immediately restores the actual world render mask");
                Destroy(popup.gameObject);
                var output = new RenderTexture(608, 1080, 24); output.Create(); scope.Rig.Camera.targetTexture = output;
                scope.Rig.Camera.Render();
                var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false); RenderTexture.active = output;
                pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                File.WriteAllBytes(Path.Combine(work, "opening-island-entry-" + visit + ".png"), pixels.EncodeToPNG());
                var frame = pixels.GetPixels32();
                var renderers = model.GetComponentsInChildren<Renderer>();
                var flags = renderers.Select(renderer => renderer.forceRenderingOff).ToArray();
                try
                {
                    foreach (var renderer in renderers) renderer.forceRenderingOff = true;
                    GL.Clear(true, true, Color.clear); scope.Rig.Camera.Render();
                    pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                    var hidden = pixels.GetPixels32();
                    Require(frame.Where((color, index) => !color.Equals(hidden[index])).Count() > 100,
                        "The actual character contributes visible pixels to the island camera output");
                }
                finally { for (int i = 0; i < renderers.Length; i++) renderers[i].forceRenderingOff = flags[i]; }
                scope.Rig.Camera.targetTexture = null; RenderTexture.active = null;
                output.Release(); Destroy(output); Destroy(pixels);
                if (visit == 0)
                {
                    var graph = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))["SavingChick"];
                    var raw = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/island-stories").text)["graphs"]["SavingChick"]["nodes"]["53"];
                    var node = new Map10RuntimeStoryNode { id = 53, type = "CameraMoveAndUnlockAreaNode", sourceJson = raw.ToString(),
                        moveTargetX = 34, moveTargetY = 37, ports = new[] { new Map10RuntimeStoryPort {
                            name = "Exit", connections = new[] { new Map10RuntimeStoryConnection { nodeId = 98765, port = "Entry" } } } } };
                    var visibility = (OfflineMapGridVisibility)Read(runtime, "mapGridVisibility");
                    Require(!visibility.IsVisible(new Pos2d(34, 37)), "The authored rescue target begins beneath real island fog");
                    bool resumed = false;
                    var execute = typeof(OfficialMainlineMapRuntime).GetMethod("ExecuteStoryNode", BindingFlags.Instance | BindingFlags.NonPublic);
                    execute.Invoke(runtime, new object[] { graph, node, (Action<int>)(next => { Require(next == 98765, "Unlock follows its authored exit"); resumed = true; }) });
                    Require(!resumed, "Animated camera unlock keeps the story waiting");
                    float unlockDeadline = Time.realtimeSinceStartup + 10;
                    while (!resumed)
                    {
                        Require(failure == null, "Camera-unlock logged an error: " + failure);
                        Require(Time.realtimeSinceStartup < unlockDeadline, "Camera-unlock did not resume the story");
                        yield return null;
                    }
                    Require(visibility.IsVisible(new Pos2d(34, 37)), "Rescue unlock reveals the real target cell");
                    var ground = Read(runtime, "mainlineSharedWorld");
                    var root = ground.GetType().GetProperty("Root").GetValue(ground);
                    var gridGround = root.GetType().GetProperty("Ground").GetValue(root);
                    var target = (Vector3)gridGround.GetType().GetMethod("GridToPos", new[] { typeof(float), typeof(float) }).Invoke(gridGround, new object[] { 34f, 37f });
                    var view = scope.CameraControlBrain.GetViewPos();
                    Require(Vector2.Distance(view, target) < .001f && Mathf.Abs(scope.CameraControlBrain.GetViewSize() - 7) < .001f,
                        "Real camera ends at the original rescue position and lens");
                }
                else
                {
                    Require(((OfflineMapGridVisibility)Read(runtime, "mapGridVisibility")).IsVisible(new Pos2d(34, 37)),
                        "Formal reopen restores story-unlocked visibility from the isolated save");
                }
                runtime.Close(); yield return null; yield return null;
                Debug.Log("Opening island: formal Close " + visit);
                Require(previous.enabled && previous.orthographicSize == 11 && previous.transform.position == new Vector3(3, 4, -20),
                    "Formal exit preserves the retained entry camera's complete view");
                Require(File.Exists(Path.Combine(new ProfileSlotCatalog(saves).GetSlotDirectory(slot), "map-10-save.json")),
                    "Formal entry and exit persist the isolated map position");
                Require(failure == null, "Original exit logged an error: " + failure);
            }
        }
    }
}
