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
using Zjcs.Offline.World;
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
        if (Application.isBatchMode)
            throw new InvalidOperationException("Run this fixture through the internal-display guard without -batchmode; the original mask waits for WaitForEndOfFrame.");
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned island validation project.");
        // This process supplies its own entry scene and isolated profile. Use the
        // existing editor diagnostic gate before AfterSceneLoad can start login.
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        ConfigurePortraitGameView();
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static object Read(object owner, string name) => owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public).GetValue(owner);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }

    static void ConfigurePortraitGameView()
    {
        var editor = typeof(EditorWindow).Assembly;
        var sizesType = editor.GetType("UnityEditor.GameViewSizes");
        var sizes = typeof(ScriptableSingleton<>).MakeGenericType(sizesType).GetProperty("instance").GetValue(null);
        var group = sizesType.GetMethod("GetGroup").Invoke(sizes,
            new[] { Enum.Parse(editor.GetType("UnityEditor.GameViewSizeGroupType"), "Standalone") });
        var size = Activator.CreateInstance(editor.GetType("UnityEditor.GameViewSize"),
            BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null,
            new object[] { Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeType"), 1), 608, 1080, "Isolated opening island" }, null);
        group.GetType().GetMethod("AddCustomSize").Invoke(group, new[] { size });
        int index = (int)group.GetType().GetMethod("GetTotalCount").Invoke(group, null) - 1;
        var viewType = editor.GetType("UnityEditor.GameView");
        // The launcher owns this non-input desktop; never focus the editor.
        var view = EditorWindow.GetWindow(viewType, false, "Game", false);
        viewType.GetProperty("selectedSizeIndex", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).SetValue(view, index);
        view.Repaint();
    }

    static void VerifyFirstBattleNpcPixels(OfficialMainlineMapRuntime runtime, Camera camera,
        RenderTexture output, Texture2D pixels)
    {
        var npc = (GameObject)Read(runtime, "firstBattleNpc");
        var native = npc ? npc.GetComponent<OfficialNativeMapNpcModel>() : null;
        Require(native && native.IsReady && npc.GetComponentsInChildren<OfficialMap10MonsterView>().Length == 0,
            "The first-battle NPC uses the original native model controllers");
        var renderers = npc.GetComponentsInChildren<MeshRenderer>();
        Require(renderers.Length >= 1 && renderers.All(renderer =>
            !renderer.sharedMaterial.mainTexture.name.Contains("placeholder")),
            "The native skeleton replaces its preview mesh without a duplicate legacy renderer");
        var flags = renderers.Select(renderer => renderer.forceRenderingOff).ToArray();
        camera.Render(); RenderTexture.active = output;
        pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
        var visible = pixels.GetPixels32();
        string validationRoot = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        File.WriteAllBytes(Path.Combine(validationRoot, "opening-island-npc-visible.png"), pixels.EncodeToPNG());
        try
        {
            foreach (var renderer in renderers) renderer.forceRenderingOff = true;
            camera.Render(); RenderTexture.active = output;
            pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
            var hidden = pixels.GetPixels32();
            File.WriteAllBytes(Path.Combine(validationRoot, "opening-island-npc-hidden.png"), pixels.EncodeToPNG());
            int colored = visible.Where((color, index) => !color.Equals(hidden[index])
                && Mathf.Max(color.r, color.g, color.b) - Mathf.Min(color.r, color.g, color.b) > 30).Count();
            Require(colored > 30, "The actual first-battle NPC contributes colored pixels to the island camera: " + colored);
            Debug.Log("Opening island NPC colored pixels: " + colored);
        }
        finally
        {
            for (int i = 0; i < renderers.Length; i++) renderers[i].forceRenderingOff = flags[i];
            camera.Render();
        }
    }

    static void VerifyFirstBattleRegionGate(OfficialMainlineMapRuntime runtime)
    {
        var session = (OfficialWorldMapSession)Read(runtime, "session");
        var navigation = Read(runtime, "navigation");
        var grid = navigation.GetType().GetField("currentGrid", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
        object originalGrid = grid.GetValue(navigation);
        bool originalWaiting = (bool)Read(runtime, "dialogueWaiting");
        object originalLines = Read(runtime, "dialogueLines");
        MapGridPoint? outside = null;
        for (int y = 0; y < session.Definition.Navigation.Height && outside == null; y++)
        for (int x = 0; x < session.Definition.Navigation.Width && outside == null; x++)
            if (OfficialMapNavigationView.TryGetCell(session.Definition.Navigation, x, y, out int area, out _) && area == 1)
                outside = new MapGridPoint(x, y);
        Require(outside.HasValue, "The original navigation supplies a cell outside FirstBattle region 0");
        try
        {
            // Change only the owned test process's navigation snapshot for this
            // synchronous trigger check, before any update or persistence runs.
            grid.SetValue(navigation, outside.Value);
            typeof(OfficialMainlineMapRuntime).GetField("dialogueWaiting", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(runtime, false);
            typeof(OfficialMainlineMapRuntime).GetMethod("StartFirstBattleIntroduction", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(runtime, null);
            Require(!(bool)Read(runtime, "dialogueWaiting") && ReferenceEquals(originalLines, Read(runtime, "dialogueLines")),
                "FirstBattle does not restart from another original island region");
        }
        finally
        {
            grid.SetValue(navigation, originalGrid);
            typeof(OfficialMainlineMapRuntime).GetField("dialogueWaiting", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(runtime, originalWaiting);
        }
    }

    static void VerifyCurrentFirstBattle(OfficialMainlineMapRuntime runtime)
    {
        var source = Resources.Load<TextAsset>("StoryCameraValidation/island-stories");
        Require(source, "Original island story source must be staged");
        var document = JObject.Parse(source.text);
        var expected = document["graphs"]["FirstBattle"];
        var actual = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))["FirstBattle"];
        Require(JToken.DeepEquals(GameplayNodes(JObject.Parse(actual.graphJson)["nodes"]), GameplayNodes(expected["nodes"])),
            "Formal entry loads every current FirstBattle gameplay field and connection");
        Require(actual.nodes.Length == ((JObject)expected["nodes"]).Count, "No current FirstBattle node is omitted");
        foreach (var node in actual.nodes)
        {
            var original = expected["nodes"][node.id.ToString()];
            Require(JToken.DeepEquals(GameplayNode(JObject.Parse(node.sourceJson)), GameplayNode(original)),
                "Current node parameters survive runtime parsing: " + node.id);
            var ports = (JObject)original["ports"];
            Require(node.ports.Length == ports.Count, "Current node retains all ports: " + node.id);
            foreach (var port in node.ports)
            {
                var links = ports[port.name]["connections"].Where(link => (int?)link["node"] != 0).ToArray();
                Require(port.connections.Length == links.Length, "Current port retains all links");
                for (int i = 0; i < links.Length; i++)
                    Require(port.connections[i].nodeId == (int)links[i]["node"] && port.connections[i].port == (string)links[i]["port"],
                        "Current port retains authored link order");
            }
        }
        var lines = actual.dialogueGroups.SelectMany(group => group.Lines).ToArray();
        var originals = document["dialogues"].Where(line => (string)line["StoryName"] == "FirstBattle").ToArray();
        Require(lines.Length == originals.Length, "Current FirstBattle retains every dialogue line");
        foreach (var group in actual.dialogueGroups)
        foreach (var line in group.Lines)
        {
            var original = originals.Single(candidate => (int)candidate["Id"] == group.Id && (int)candidate["Order"] == line.Order);
            string key = "dialog_FirstBattle_" + group.Id + "_" + line.Order;
            Require(line.Text == (string)document["localization"][key] && line.RoleId == (int)original["RoleId"]
                && line.VoiceEventKey == (string)original["VoiceEventKey"] && line.PlayablePath == (string)original["PlayablePath"],
                "Current dialogue retains its localized text, speaker, voice and playable: " + key);
        }
    }

    static JToken GameplayNodes(JToken source)
    {
        var nodes = (JObject)source.DeepClone();
        foreach (var property in nodes.Properties()) property.Value = GameplayNode(property.Value);
        return nodes;
    }

    static JToken GameplayNode(JToken source)
    {
        var node = (JObject)source.DeepClone();
        // The independent source extractor omits graph-editor annotations.
        // Keep every gameplay field, port and ordered link in the comparison.
        foreach (string field in new[] { "position", "Mono", "IsMonoShow" }) node.Remove(field);
        return node;
    }

    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        {
            if (type != LogType.Error && type != LogType.Exception && type != LogType.Assert) return;
            if (failure != null) return;
            failure = message;
            // Unity runs yielded child iterators outside this runner's MoveNext
            // catch. Their assertion failures must terminate this owned process.
            Debug.LogError("OPENING_ISLAND_VALIDATION_ABORTED: " + message + "\n" + stack);
            SessionState.SetBool(Active, false);
            EditorApplication.Exit(1);
        }
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            HomeInput.MouseButtonDown = _ => false; HomeInput.MouseButton = _ => false; HomeInput.MouseButtonUp = _ => false;
            HomeInput.Position = () => Vector3.zero; HomeInput.Touches = () => 0;
            Application.logMessageReceived += Observe;
            bool previousAsyncCompilation = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try
            {
                var check = Check();
                while (true)
                {
                    bool more;
                    try { more = check.MoveNext(); }
                    catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                    if (!more) break;
                    yield return check.Current;
                }
            }
            finally
            {
                ShaderUtil.allowAsyncCompilation = previousAsyncCompilation;
                Application.logMessageReceived -= Observe;
            }
            Debug.Log("OPENING_ISLAND_ENTRY_RUNTIME_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            Require(TMPro.TMP_Settings.instance, "Stage the actual shared TMP Settings before validating island UI");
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
                VerifyCurrentFirstBattle(runtime);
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
                deadline = Time.realtimeSinceStartup + 10;
                while (!(bool)Read(runtime, "dialogueWaiting"))
                {
                    Require(failure == null && Time.realtimeSinceStartup < deadline,
                        "The original camera node must finish before the first dialogue: " + failure);
                    yield return null;
                }
                Debug.Log("Opening island: native subjects ready " + visit);
                Require(failure == null, "Original entry logged an error: " + failure);
                var currentStory = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))["FirstBattle"];
                var openingDialogue = (IList)Read(runtime, "dialogueLines");
                Require((bool)Read(runtime, "dialogueWaiting") && openingDialogue.Count > 0
                    && ReferenceEquals(openingDialogue[0], currentStory.dialogueGroups.Single(group => group.Id == 0).Lines.OrderBy(line => line.Order).First()),
                    "Island entry begins the current FirstBattle dialogue rather than replaying the home-scene FirstEnterMap graph");
                Require(!(bool)typeof(OfficialMainlineMapRuntime).GetMethod("HasStory", BindingFlags.Instance | BindingFlags.NonPublic)
                        .Invoke(runtime, new object[] { "FirstEnterMap" })
                    && (int)typeof(OfficialMainlineMapRuntime).GetMethod("GetStoryPlayCount", BindingFlags.Instance | BindingFlags.NonPublic)
                        .Invoke(runtime, new object[] { "FirstEnterMap" }) == 0,
                    "Entering and reopening the island must not fabricate completion or play count for the home tutorial");
                VerifyFirstBattleRegionGate(runtime);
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
                // The authored Add NPC node does not wait for FeiLe_appear.
                // Inspect the finished original entrance rather than its transparent first frame.
                var playables = (IDictionary)Read(runtime, "officialPlayables");
                yield return new WaitForSeconds(((Map10RuntimePlayable)playables["FeiLe_appear"]).Duration);
                yield return null;
                scope.Rig.Camera.Render();
                var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false); RenderTexture.active = output;
                VerifyFirstBattleNpcPixels(runtime, scope.Rig.Camera, output, pixels);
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
                var overlayCanvases = UnityEngine.Object.FindObjectsOfType<Canvas>()
                    .Where(value => value.renderMode == RenderMode.ScreenSpaceOverlay)
                    .Select(value => (Canvas: value, Mode: value.renderMode, Camera: value.worldCamera, Distance: value.planeDistance)).ToArray();
                int originalMask = scope.Rig.Camera.cullingMask;
                var pipeline = UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline;
                var qualityPipeline = QualitySettings.renderPipeline;
                var sceneRenderers = UnityEngine.Object.FindObjectsOfType<Renderer>(true)
                    .Where(value => !value.transform.IsChildOf(canvas.transform))
                    .Select(value => (Renderer: value, Hidden: value.forceRenderingOff)).ToArray();
                var uiCamera = new GameObject("Owned entry UI capture camera").AddComponent<Camera>();
                try
                {
                    // Keep the actual URP world render, then draw the scene's
                    // overlay through a UI camera. The 2D world renderer does
                    // not include screen overlays in Camera.Render in batch mode.
                    scope.Rig.Camera.Render(); RenderTexture.active = output;
                    pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                    var beforeUi = pixels.GetPixels32();
                    foreach (var item in sceneRenderers) item.Renderer.forceRenderingOff = true;
                    UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline = null; QualitySettings.renderPipeline = null;
                    uiCamera.orthographic = true; uiCamera.clearFlags = CameraClearFlags.Depth;
                    uiCamera.targetTexture = output; uiCamera.cullingMask = 0;
                    foreach (var overlay in overlayCanvases)
                    {
                        overlay.Canvas.renderMode = RenderMode.ScreenSpaceCamera; overlay.Canvas.worldCamera = uiCamera;
                        overlay.Canvas.planeDistance = 1f;
                    }
                    foreach (var graphic in UnityEngine.Object.FindObjectsOfType<Graphic>())
                        uiCamera.cullingMask |= 1 << graphic.gameObject.layer;
                    Canvas.ForceUpdateCanvases(); uiCamera.Render();
                    var dialogueText = UnityEngine.Object.FindObjectsOfType<TMPro.TMP_Text>().Single(text => text.name == "TalkText");
                    dialogueText.ForceMeshUpdate();
                    Require(dialogueText.isActiveAndEnabled && dialogueText.textInfo?.characterCount > 0
                        && dialogueText.textInfo.meshInfo.Sum(mesh => mesh.vertexCount) > 0,
                        "The actual authored dialogue generates visible text geometry");
                    RenderTexture.active = output; pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                    File.WriteAllBytes(Path.Combine(work, "opening-island-entry-ui-" + visit + ".png"), pixels.EncodeToPNG());
                    Require(pixels.GetPixels32().Where((color, index) => !color.Equals(beforeUi[index])).Count() > 1000,
                        "The actual running overlay contributes visible UI pixels to the entry capture");
                }
                finally
                {
                    foreach (var overlay in overlayCanvases.Reverse())
                    {
                        overlay.Canvas.renderMode = overlay.Mode; overlay.Canvas.worldCamera = overlay.Camera;
                        overlay.Canvas.planeDistance = overlay.Distance;
                    }
                    scope.Rig.Camera.cullingMask = originalMask; Canvas.ForceUpdateCanvases();
                    foreach (var item in sceneRenderers) if (item.Renderer) item.Renderer.forceRenderingOff = item.Hidden;
                    UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = qualityPipeline;
                    uiCamera.targetTexture = null; Destroy(uiCamera.gameObject);
                }
                scope.Rig.Camera.targetTexture = null; RenderTexture.active = null;
                output.Release(); Destroy(output); Destroy(pixels);
                var nativeNpc = ((GameObject)Read(runtime, "firstBattleNpc")).GetComponent<OfficialNativeMapNpcModel>();
                var appearance = Read(nativeNpc, "appearance");
                Require((int)appearance.GetType().GetProperty("OpenTextureHandles").GetValue(appearance) > 0,
                    "The native NPC owns actual appearance texture leases");
                var nativeAnimator = nativeNpc.GetComponentInChildren<Animator>();
                foreach (string animation in new[] { "appear_01", "disappear_01" })
                {
                    ((OfficialMap10EntityView)Read(runtime, "entityView")).PlayStoryEntityAnimation(nativeNpc.gameObject, animation);
                    Require(nativeAnimator.GetCurrentAnimatorStateInfo(0).IsName(animation),
                        "The shared map animation route drives the original NPC animator: " + animation);
                    yield return null;
                    Require(nativeNpc.IsReady && failure == null, "Native NPC animation remains valid: " + animation);
                }
                nativeNpc.PlayAnimation("Idle_01");
                if (visit == 1)
                {
                    var navigation = Read(runtime, "navigation");
                    var navType = navigation.GetType();
                    var pointerProperty = navType.GetProperty("PointerPressProvider");
                    var gridField = navType.GetField("currentGrid", BindingFlags.Public | BindingFlags.Instance);
                    var pathField = navType.GetField("movementPath", BindingFlags.Public | BindingFlags.Instance);
                    var currentGraph = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))["FirstBattle"];
                    var ui = Read(Read(runtime, "hud"), "ui");
                    Button NextButton()
                    {
                        var node = (GameObject)ui.GetType().GetMethod("Find").Invoke(ui, new object[] { "TalkDialog", "/TalkDialog/NextBtn" });
                        return node ? node.GetComponent<Button>() : null;
                    }
                    deadline = Time.realtimeSinceStartup + 10;
                    while ((bool)Read(runtime, "dialogueWaiting"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "First dialogue advances through its actual UI button");
                        NextButton()?.onClick.Invoke(); yield return null;
                    }
                    deadline = Time.realtimeSinceStartup + 10;
                    while (!(bool)Read(runtime, "storyWaitingForMapClick"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "The official graph reaches its map-click node");
                        yield return null;
                    }
                    var beforeClick = (MapGridPoint)gridField.GetValue(navigation);
                    for (int idle = 0; idle < 5; idle++) yield return null;
                    Require(((MapGridPoint)gridField.GetValue(navigation)).Equals(beforeClick) && pathField.GetValue(navigation) == null,
                        "The official first movement waits for a real map click instead of walking automatically");
                    var position = (Vector3)navType.GetMethod("GridToWorld").Invoke(navigation, new object[] { new MapGridPoint(23, 22) });
                    Vector2 click = scope.Rig.Camera.WorldToScreenPoint(position);
                    var uiHits = new System.Collections.Generic.List<RaycastResult>();
                    EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = click }, uiHits);
                    deadline = Time.realtimeSinceStartup + 5;
                    while (uiHits.Any(hit => hit.gameObject.name == "ColorMask"))
                    {
                        Require(Time.realtimeSinceStartup < deadline, "The original mask opening transition finishes");
                        yield return null;
                        uiHits.Clear();
                        EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = click }, uiHits);
                    }
                    if (uiHits.Count != 0)
                    {
                        Debug.Log("FIRST_BATTLE_MAP_CLICK_BLOCKED pointer=" + click + " screen=" + Screen.width + "x" + Screen.height
                            + " objects=" + string.Join(";", uiHits.Select(hit => AnimationUtility.CalculateTransformPath(hit.gameObject.transform, null)
                                + " rect=" + (hit.gameObject.GetComponent<RectTransform>()?.rect.ToString() ?? "none")
                                + " graphic=" + hit.gameObject.GetComponent<Graphic>()?.GetType().Name)));
                        ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-map-click-blocked.png"));
                        yield return new WaitForEndOfFrame(); yield return null;
                    }
                    Require(uiHits.Count == 0, "The authored target is inside the actual mask opening: "
                        + string.Join(",", uiHits.Select(hit => AnimationUtility.CalculateTransformPath(hit.gameObject.transform, null))));
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-map-click.png"));
                    yield return new WaitForEndOfFrame();
                    Debug.Log("FirstBattle target pointer " + click + " screen=" + Screen.width + "x" + Screen.height
                        + " hits=" + string.Join(",", uiHits.Select(hit => hit.gameObject.name))
                        + " grid=" + beforeClick.X + "," + beforeClick.Y);
                    bool delivered = false;
                    pointerProperty.SetValue(navigation, (Func<Vector2?>)(() => {
                        if (delivered) return null; delivered = true; return click;
                    }));
                    deadline = Time.realtimeSinceStartup + 15;
                    while (!(bool)Read(runtime, "dialogueWaiting"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The original map-click mask accepts the injected target and waits for movement: " + failure);
                        yield return null;
                    }
                    pointerProperty.SetValue(navigation, (Func<Vector2?>)(() => null));
                    var afterClick = (MapGridPoint)gridField.GetValue(navigation);
                    var secondGroup = (IList)Read(runtime, "dialogueLines");
                    Require(afterClick.Equals(new MapGridPoint(23, 22))
                        && ReferenceEquals(secondGroup[0], currentGraph.dialogueGroups.Single(group => group.Id == 1).Lines.OrderBy(line => line.Order).First()),
                        "Arrival at the source-authored target advances the graph to dialogue group 1");
                    Debug.Log("FIRST_BATTLE_GRAPH_MAP_CLICK_PASSED");
                    deadline = Time.realtimeSinceStartup + 10;
                    while ((bool)Read(runtime, "dialogueWaiting"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "Second dialogue advances through its actual UI button");
                        NextButton()?.onClick.Invoke(); yield return null;
                    }
                    deadline = Time.realtimeSinceStartup + 10;
                    while (!(bool)Read(runtime, "storyWaitingForMapClick"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "The graph reaches its original monster-click guide");
                        yield return null;
                    }
                    var monster = typeof(OfficialMainlineMapRuntime).GetMethod("ResolveStoryEntityPort", BindingFlags.Instance | BindingFlags.NonPublic)
                        .Invoke(runtime, new object[] { currentGraph, currentGraph.nodes.Single(node => node.id == 17), "Entity" });
                    int monsterPlacement = (int)Read(monster, "PlacementId");
                    var monsterView = ((OfficialMap10EntityView)Read(runtime, "entityView")).FindEntityObject(monsterPlacement);
                    Require(monsterView, "The source-selected nearest monster has an actual map display");
                    yield return new WaitForEndOfFrame(); yield return null;
                    click = scope.Rig.Camera.WorldToScreenPoint(monsterView.transform.position);
                    uiHits.Clear(); EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = click }, uiHits);
                    deadline = Time.realtimeSinceStartup + 5;
                    while (uiHits.Count > 0)
                    {
                        Require(Time.realtimeSinceStartup < deadline, "The source-selected monster aligns with the actual mask after the camera update: "
                            + string.Join(",", uiHits.Select(hit => hit.gameObject.name)));
                        yield return null;
                        click = scope.Rig.Camera.WorldToScreenPoint(monsterView.transform.position);
                        uiHits.Clear();
                        EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = click }, uiHits);
                    }
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-monster-click.png"));
                    yield return new WaitForEndOfFrame();
                    yield return null; yield return null;
                    Require(uiHits.Count == 0, "The source-selected monster is inside the actual mask opening: "
                        + string.Join(",", uiHits.Select(hit => hit.gameObject.name)) + " pointer=" + click + " placement=" + monsterPlacement);
                    delivered = false;
                    pointerProperty.SetValue(navigation, (Func<Vector2?>)(() => {
                        if (delivered) return null; delivered = true;
                        return (Vector2)scope.Rig.Camera.WorldToScreenPoint(monsterView.transform.position);
                    }));
                    deadline = Time.realtimeSinceStartup + 60;
                    while (Read(runtime, "battleController") is not object currentBattle
                        || !(bool)currentBattle.GetType().GetProperty("IsInitialized").GetValue(currentBattle))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The original monster click enters the actual battle: " + failure);
                        yield return null;
                    }
                    pointerProperty.SetValue(navigation, (Func<Vector2?>)(() => null));
                    Debug.Log("FIRST_BATTLE_GRAPH_MONSTER_CLICK_PASSED placement=" + monsterPlacement);
                    var battle = Read(runtime, "battleController");
                    string BattlePhase() => battle.GetType().GetProperty("Phase").GetValue(battle).ToString();
                    var storyNodes = Read(runtime, "storyUiNodes");
                    deadline = Time.realtimeSinceStartup + 15;
                    GameObject startNode;
                    while ((startNode = (GameObject)storyNodes.GetType().GetMethods().Single(method => method.Name == "GetNode" && !method.IsGenericMethod)
                        .Invoke(storyNodes, new object[] { "FightMainPanel.StartBtn" })) == null || !startNode.activeInHierarchy)
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "The actual battle HUD registers the authored start button: " + failure);
                        yield return null;
                    }
                    yield return new WaitForEndOfFrame();
                    yield return null;
                    var startButton = startNode.GetComponent<Button>();
                    Require(((NativeStoryMaskHost)Read(runtime, "storyMasks")).isActiveAndEnabled,
                        "The native global story mask remains active while the battle hides map windows");
                    Require(scope.Rig.Camera.enabled, "The battle keeps the shared island output camera enabled");
                    Require(startButton && startButton.interactable && BattlePhase() == "Preparing",
                        "The official battle awaits the actual guided start button");
                    var startCanvas = startNode.GetComponentInParent<Canvas>();
                    var startCamera = startCanvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : startCanvas.worldCamera;
                    deadline = Time.realtimeSinceStartup + 10;
                    while (true)
                    {
                        click = RectTransformUtility.WorldToScreenPoint(startCamera, ((RectTransform)startNode.transform).TransformPoint(((RectTransform)startNode.transform).rect.center));
                        uiHits.Clear();
                        EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = click }, uiHits);
                        if (uiHits.Count > 0 && (uiHits[0].gameObject == startNode || uiHits[0].gameObject.transform.IsChildOf(startNode.transform))) break;
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "The actual start button is inside the original guide opening: " + string.Join(",", uiHits.Select(hit => hit.gameObject.name)));
                        yield return null;
                    }
                    float settled = Time.realtimeSinceStartup + 3;
                    while (Time.realtimeSinceStartup < settled) yield return null;
                    var startVisualRoot = startNode.transform.parent;
                    Debug.Log("FIRST_BATTLE_START_VISUALS " + string.Join(";", startVisualRoot.GetComponentsInChildren<Graphic>(true)
                        .Select(graphic => graphic.name + " active=" + graphic.gameObject.activeInHierarchy + " alpha=" + graphic.color.a
                            + " rendererAlpha=" + graphic.canvasRenderer.GetAlpha()
                            + (graphic is Image image ? " sprite=" + (image.sprite ? image.sprite.name : "null") : string.Empty))));
                    Debug.Log("FIRST_BATTLE_START_ANCESTORS " + string.Join(";", startNode.GetComponentsInParent<CanvasGroup>(true)
                        .Select(group => group.name + " alpha=" + group.alpha)));
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-start-button-settled.png"));
                    yield return new WaitForEndOfFrame(); yield return null; yield return null;
                    startButton.onClick.Invoke();
                    yield return null; yield return null;
                    deadline = Time.realtimeSinceStartup + 15;
                    while (BattlePhase() == "Preparing")
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "The authored start button begins the actual battle: " + failure);
                        yield return null;
                    }
                    while (Read(runtime, "storyBattleResultWait") == null)
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null, "The actual button click resumes the source graph into its battle-result wait: " + failure);
                        yield return null;
                    }
                    Require((bool)Read(runtime, "storyRunning") && !(bool)Read(runtime, "dialogueWaiting"),
                        "The source graph waits for the battle result after its actual start-button click");
                    Debug.Log("FIRST_BATTLE_GRAPH_START_BUTTON_PASSED");
                    settled = Time.realtimeSinceStartup + 3;
                    while (Time.realtimeSinceStartup < settled)
                    {
                        Require(failure == null, "The actual first battle starts without a runtime failure: " + failure);
                        yield return null;
                    }
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-playing.png"));
                    yield return new WaitForEndOfFrame(); yield return null; yield return null;
                    Debug.Log("FIRST_BATTLE_PLAYING_STATE phase=" + BattlePhase()
                        + " camera=" + scope.Rig.Camera.transform.position + " mask=" + scope.Rig.Camera.cullingMask
                        + " enabled=" + scope.Rig.Camera.enabled);
                    deadline = Time.realtimeSinceStartup + 180;
                    string observedPhase = null;
                    while (!(bool)Read(runtime, "dialogueWaiting"))
                    {
                        var currentBattle = Read(runtime, "battleController");
                        string phase = currentBattle == null ? "Closed" : BattlePhase();
                        if (phase != observedPhase)
                        {
                            observedPhase = phase;
                            Debug.Log("FIRST_BATTLE_RESULT_PHASE " + phase);
                        }
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The actual battle completes into its authored post-battle dialogue: phase=" + phase + " failure=" + failure);
                        yield return null;
                    }
                    Require(Read(runtime, "battleController") == null && Read(runtime, "storyBattleResultWait") == null,
                        "WaitGameResult waits for actual battle destruction before the next dialogue");
                    var postBattleLines = (IList)Read(runtime, "dialogueLines");
                    Require(ReferenceEquals(postBattleLines[0], currentGraph.dialogueGroups.Single(group => group.Id == 2).Lines.OrderBy(line => line.Order).First()),
                        "The real result follows the original FirstBattle dialogue group 2");
                    deadline = Time.realtimeSinceStartup + 10;
                    TMPro.TMP_Text postBattleText;
                    do
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The authored post-battle text finishes its portrait transition and typewriter");
                        yield return null;
                        postBattleText = UnityEngine.Object.FindObjectsOfType<TMPro.TMP_Text>()
                            .SingleOrDefault(text => text.name == "TalkText");
                        postBattleText?.ForceMeshUpdate();
                    } while ((bool)Read(runtime, "dialogueContentSwitchWaiting") || postBattleText == null
                        || string.IsNullOrWhiteSpace(postBattleText.text) || postBattleText.textInfo.characterCount == 0
                        || postBattleText.maxVisibleCharacters < postBattleText.textInfo.characterCount);
                    Require(postBattleText.textInfo.characterInfo.Any(character => character.isVisible),
                        "The post-battle dialogue renders visible glyphs before its screenshot and next-button input");
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-post-dialogue.png"));
                    yield return new WaitForEndOfFrame(); yield return null; yield return null;
                    Debug.Log("FIRST_BATTLE_GRAPH_RESULT_PASSED");
                    deadline = Time.realtimeSinceStartup + 10;
                    while ((bool)Read(runtime, "dialogueWaiting"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "Post-battle dialogue advances through its actual UI button");
                        NextButton()?.onClick.Invoke(); yield return null;
                    }
                    deadline = Time.realtimeSinceStartup + 10;
                    while (!(bool)Read(runtime, "storyWaitingForMapClick"))
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The source graph reaches the post-battle type-503 entity guide");
                        yield return null;
                    }
                    var collectTarget = typeof(OfficialMainlineMapRuntime).GetMethod("ResolveStoryEntityPort", BindingFlags.Instance | BindingFlags.NonPublic)
                        .Invoke(runtime, new object[] { currentGraph, currentGraph.nodes.Single(node => node.id == 43), "Entity" });
                    int collectPlacement = (int)Read(collectTarget, "PlacementId");
                    Require((int)Read(collectTarget, "TypeId") == 503 && (int)Read(collectTarget, "Region") == 0,
                        "The original nearest-entity node selects a type-503 entity in region 0");
                    var collectView = ((OfficialMap10EntityView)Read(runtime, "entityView")).FindEntityObject(collectPlacement);
                    Require(collectView && collectView.activeInHierarchy, "The authored post-battle target has a visible map display");
                    yield return new WaitForEndOfFrame(); yield return null;
                    deadline = Time.realtimeSinceStartup + 10;
                    while (true)
                    {
                        click = scope.Rig.Camera.WorldToScreenPoint(collectView.transform.position);
                        uiHits.Clear(); EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = click }, uiHits);
                        if (uiHits.Count == 0) break;
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The original post-battle guide opening accepts its target: " + string.Join(",", uiHits.Select(hit => hit.gameObject.name)));
                        yield return null;
                    }
                    settled = Time.realtimeSinceStartup + 3;
                    while (Time.realtimeSinceStartup < settled)
                    {
                        Require(failure == null, "The original post-battle guide finishes its mask transition");
                        yield return null;
                    }
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "first-battle-collect-guide.png"));
                    yield return new WaitForEndOfFrame(); yield return null;
                    delivered = false;
                    pointerProperty.SetValue(navigation, (Func<Vector2?>)(() => {
                        if (delivered) return null; delivered = true;
                        return (Vector2)scope.Rig.Camera.WorldToScreenPoint(collectView.transform.position);
                    }));
                    int FirstBattleCount() => (int)typeof(OfficialMainlineMapRuntime)
                        .GetMethod("GetStoryPlayCount", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(runtime, new object[] { "FirstBattle" });
                    deadline = Time.realtimeSinceStartup + 20;
                    while (FirstBattleCount() == 0)
                    {
                        Require(Time.realtimeSinceStartup < deadline && failure == null,
                            "The real post-battle click advances the original wait and FinishStory node: " + failure);
                        yield return null;
                    }
                    pointerProperty.SetValue(navigation, (Func<Vector2?>)(() => null));
                    Require(FirstBattleCount() == 1, "The authored finish records exactly one completed FirstBattle play");
                    Debug.Log("FIRST_BATTLE_GRAPH_FINISH_PASSED placement=" + collectPlacement);
                }
                if (visit == 0)
                {
                    var graph = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))["SavingChick"];
                    var sourceGraphs = Resources.Load<TextAsset>("StoryCameraValidation/island-stories");
                    Require(sourceGraphs, "The current original island story graphs must be staged for the entry check");
                    var raw = JObject.Parse(sourceGraphs.text)["graphs"]["SavingChick"]["nodes"]["53"];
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
                var closedStoryNodes = Read(runtime, "storyUiNodes");
                Require(closedStoryNodes.GetType().GetMethods().Single(method => method.Name == "GetNode" && !method.IsGenericMethod)
                    .Invoke(closedStoryNodes, new object[] { "FightMainPanel.StartBtn" }) == null,
                    "Closing the real battle unregisters its source-authored story button");
                Require((int)appearance.GetType().GetProperty("OpenTextureHandles").GetValue(appearance) == 0
                    && (int)appearance.GetType().GetProperty("OpenAssetHandles").GetValue(appearance) == 0,
                    "Formal map exit releases native NPC texture and animation-asset leases before reopening");
                Debug.Log("Opening island: formal Close " + visit);
                Require(previous.enabled && previous.orthographicSize == 11 && previous.transform.position == new Vector3(3, 4, -20),
                    "Formal exit preserves the retained entry camera's complete view");
                Require(File.Exists(Path.Combine(new ProfileSlotCatalog(saves).GetSlotDirectory(slot), "map-10-save.json")),
                    "Formal entry and exit persist the isolated map position");
                Require(failure == null, "Original exit logged an error: " + failure);
            }
            var reopenedModel = CharacterCreationNativeModelFactory.CreateWorldModel(slot, saves, out string reopenedName);
            var reopened = new GameObject("Original first-battle condition restore").AddComponent<OfficialMainlineMapRuntime>();
            reopened.KeyDownProvider = _ => false; reopened.MapMusicVolume = reopened.MapVoiceVolume = () => 0;
            reopened.Begin(10, slot, saves, canvas.transform, reopenedModel, reopenedName, null);
            var reopenedCamera = (OfflineWorldCameraSession)Read(reopened, "nativeWorldCamera");
            float restoreDeadline = Time.realtimeSinceStartup + 120;
            while (!reopenedCamera.IsReady)
            {
                Require(failure == null && Time.realtimeSinceStartup < restoreDeadline, "Reopen restores the original first-battle condition");
                yield return null;
            }
            yield return null; yield return null;
            bool StoryFinished(string key) => (bool)typeof(OfficialMainlineMapRuntime)
                .GetMethod("HasStory", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(reopened, new object[] { key });
            int restoredCount = (int)typeof(OfficialMainlineMapRuntime)
                .GetMethod("GetStoryPlayCount", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(reopened, new object[] { "FirstBattle" });
            string reopenedStory = (string)Read(reopened, "activeStoryRootKey");
            Require(StoryFinished("FirstBattle") && restoredCount == 1
                && (!(bool)Read(reopened, "storyRunning") || reopenedStory != "FirstBattle"),
                "The authored FirstBattle finish restores exactly one completed play without replay after reopening: " + reopenedStory);
            reopened.Close(); yield return null; yield return null;
        }
    }
}
