using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeActorGraphs;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Home;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Offline.HomeNativeTime;
using Zjcs.Official.HomeNativeTime;
using Zjcs.Official.HomeEntityRuntime;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeUI;
using Newtonsoft.Json.Linq;
using Object = UnityEngine.Object;

public static class HomePlayerGraphValidation
{
    const string Key = "Zjcs.HomePlayerGraphValidation";
    static bool started; static int checks, errors;
    static readonly List<string> diagnostics = new List<string>();
    static void Need(bool value, string message) { if (!value) throw new InvalidOperationException(message); checks++; }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var owner = new DirectoryInfo(Application.dataPath);
        while (owner != null && !File.Exists(Path.Combine(owner.FullName, ".zjcs-validation.json"))) owner = owner.Parent;
        if (owner == null || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))) throw new InvalidOperationException("Owned validation project required");
        var prior = Environment.GetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION");
        SessionState.SetBool(Key + ".hadEnv", prior != null); SessionState.SetString(Key + ".env", prior ?? "");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        SessionState.SetBool(Key, true); SessionState.SetInt(Key + ".result", 1);
        SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 600);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); Hook(); EditorApplication.EnterPlaymode();
    }
    [InitializeOnLoadMethod] static void Hook()
    {
        if (!SessionState.GetBool(Key, false)) return;
        started = false; Application.logMessageReceived -= Observe; Application.logMessageReceived += Observe;
        EditorApplication.update -= Tick; EditorApplication.update += Tick;
        EditorApplication.playModeStateChanged -= Mode; EditorApplication.playModeStateChanged += Mode;
    }
    static void Observe(string message, string trace, LogType kind) { if (kind == LogType.Error || kind == LogType.Exception || kind == LogType.Assert) { errors++; diagnostics.Add(message); } }
    static void Mode(PlayModeStateChange state)
    {
        if (state != PlayModeStateChange.EnteredEditMode || !SessionState.GetBool(Key, false)) return;
        SessionState.SetBool(Key, false); Application.logMessageReceived -= Observe; EditorApplication.update -= Tick; EditorApplication.playModeStateChanged -= Mode;
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", SessionState.GetBool(Key + ".hadEnv", false) ? SessionState.GetString(Key + ".env", "") : null);
        EditorApplication.Exit(SessionState.GetInt(Key + ".result", 1));
    }
    static void Tick()
    {
        if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", 0)) { Debug.LogError("Native Home playables timed out"); EditorApplication.Exit(1); return; }
        if (started || !EditorApplication.isPlaying || EditorApplication.isCompiling) return;
        started = true; new GameObject("Original Home player graph").AddComponent<Runner>().StartCoroutine(Verify());
    }
    sealed class Runner : MonoBehaviour { }
    static IEnumerator Verify()
    {
        var stack = new Stack<IEnumerator>(); stack.Push(Steps());
        while (stack.Count > 0)
        {
            object value = null; Exception failure = null;
            try { var current = stack.Peek(); if (!current.MoveNext()) { stack.Pop(); continue; } value = current.Current; if (value is IEnumerator nested) { stack.Push(nested); continue; } }
            catch (Exception caught) { failure = caught; }
            if (failure != null) { Debug.LogException(failure); break; }
            yield return value;
        }
        foreach (var step in stack) (step as IDisposable)?.Dispose();
        if (stack.Count == 0 && errors == 0) { Debug.Log("HOME_PLAYER_GRAPH_PASSED: " + checks + " checks; production player view and host, real graph/animation resources, actual room/bed authoring, forced story, movement, channels, sleep, fade and unchanged saves; room visual/UI acceptance remains separate."); SessionState.SetInt(Key + ".result", 0); }
        if (errors > 0) Debug.LogError("Unexpected player graph diagnostics: " + string.Join("; ", diagnostics.Distinct()));
        EditorApplication.isPlaying = false;
    }
    sealed class Token : IDisposable { public Action End; public void Dispose() { var end = End; End = null; end?.Invoke(); } }
    static Transform Slots(JToken data, Transform parent)
    {
        var node = new GameObject((string)data["name"]).transform; node.SetParent(parent, false);
        node.localPosition = new Vector3((float)data["position"][0], (float)data["position"][1], (float)data["position"][2]);
        node.localRotation = new Quaternion((float)data["rotation"][0], (float)data["rotation"][1], (float)data["rotation"][2], (float)data["rotation"][3]);
        node.localScale = new Vector3((float)data["scale"][0], (float)data["scale"][1], (float)data["scale"][2]);
        foreach (var child in data["children"] ?? new JArray()) Slots(child, node);
        return node;
    }
    static IEnumerator Steps()
    {
        int oldCapture = Time.captureFramerate; Time.captureFramerate = 60;
        try {
        AudioListener.volume = 0; Application.runInBackground = true;
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var appearance = Resources.Load<AppearanceConfig>("Combat/SceneAppearance/AppearanceConfig");
        var resolver = new ProfessionAppearanceResolver(tables);
        var slots = new ProfileSlotCatalog(Path.Combine(work, "profiles"));
        using var loader = new HomeNativePrefabLoader();
        foreach (int sex in new[] { 0, 1 }) {
            string slot = slots.CreateSlot(); var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            var defaults = resolver.BuildDefaultAppearanceData(appearance, (Sex)sex, Profession.None);
            Need(profile.ApplyCharacterMutation(player => {
                player.CharacterCreated = true; player.CharacterName = "共用家园行为"; player.Wardrobe.Sex = sex;
                foreach (var pair in defaults.SkinMap) player.Wardrobe.BaseSkins.Add(new OfflineAppearanceSkin { Type = (int)pair.Key, Id = pair.Value.SkinId });
                foreach (var pair in defaults.DyeMap) player.Wardrobe.Dyes.Add(new OfflineAppearanceDye { Type = (int)pair.Key, ColorId = pair.Value.ColorId,
                    Hue = pair.Value.Hsv.H, Saturation = pair.Value.Hsv.S, Value = pair.Value.Hsv.V });
            }, "home-graph:create").IsApplied, "Isolated native saved source character");
            string saved = JsonUtility.ToJson(profile.Save);
            var parent = new GameObject("Production Home graph scene");
            var scene = new HomeSceneView(HomeAssetCatalog.LoadDefault(), parent.transform);
            using var sceneToken = new Token { End = scene.Dispose };
            using var environment = new HomeEnvironmentView(scene, 1000000, 999999);
            var initialTime = ((Zjcs.Official.HomeEnvironmentTime.IHomeEnvironmentManager)environment).Config.Value;
            environment.HomeDateTime.Update(12 * 3600 - environment.HomeDateTime.GetHomeDayTime().GetSecondsSinceStartOfDay(initialTime));
            environment.Tick(1f / 60f);
            using var time = new OfflineHomeNativeTime(() => environment.PlayableDeltaTime, () => environment.PlayableTimeScale); time.Enable();
            var holder = new GameObject("Actual room navigation instances"); holder.SetActive(false); holder.transform.SetParent(scene.Root.transform, false);
            var themeSlots = Slots(JObject.Parse(Resources.Load<TextAsset>("Home/native-theme-slots").text)["root"], holder.transform);
            using var houseLease = loader.LoadPrefab("Home/Dynamic/Theme/House/House");
            using var outsideLease = loader.LoadPrefab("Home/Dynamic/Theme/HouseOutside/HouseOutside");
            using var bedLease = loader.LoadPrefab("Home/Dynamic/Furniture/Bed/Bed");
            Need(houseLease.Result && outsideLease.Result && bedLease.Result, "Actual room, exterior and bed resources");
            var house = Object.Instantiate(houseLease.Result, themeSlots.GetComponentsInChildren<Transform>(true).Single(t => t.name == "HouseSlot"), false);
            var outside = Object.Instantiate(outsideLease.Result, themeSlots.GetComponentsInChildren<Transform>(true).Single(t => t.name == "HouseOutsideSlot"), false);
            var bed = Object.Instantiate(bedLease.Result, house.GetComponent<HomeSlotEntityData>().FurnitureDict[EFurniture.Bed], false);
            using var registry = new HomeNativeEntityRegistry(_ => bed, type => type == HomeThemeType.House ? house : outside);
            registry.Add(house); registry.Add(outside); registry.Add(bed);
            using var view = new HomePlayerActorView(scene, Path.Combine(Application.streamingAssetsPath, "Home/player-runtime.json"), slot, Path.Combine(work, "profiles"));
            bool hasBed = true, limited = false; string ground = "Ground";
            var notifications = new List<string>(); var events = new List<Zjcs.Official.HomeFurniture.ActionEventData>();
            view.InitializeGraph(environment, registry, () => ground, type => type == EFurniture.Bed && hasBed,
                () => limited, value => events.Add(value), (id, timing, immediate) => notifications.Add(id + ":" + timing),
                animator => { time.Events.Publish(new HomeTimeDriveAnimatorData { Animator = animator, IsRegister = true });
                    return new Token { End = () => time.Events.Publish(new HomeTimeDriveAnimatorData { Animator = animator, IsRegister = false }) }; });
            Need(view.GraphHost != null, "Production view owns the shared original player graph");
            Need(!view.IsWearingSleepCloth(), "Initial daytime source appearance is retained");
            var renderer = view.GameObject.GetComponent<ProfessionNativeSceneRenderer>();
            var animator = view.GameObject.GetComponent<Animator>();
            scene.Camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
            var target = new RenderTexture(720, 1280, 24); target.Create(); scene.Camera.targetTexture = target;
            view.PlayStoryBehaviour("StoryStun");
            for (int frame = 0; frame < 100; frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Need(view.GraphHost.Blackboard.SelectedBehaviourId == "StoryStun", "Official forced decision resolves the real ground point");
            Need(animator.GetCurrentAnimatorClipInfo(0).Any(value => value.clip.name == "home/wakeUp_02"), "Graph plays actual prone override");
            Capture(scene.Camera, target, view.Transform, Path.Combine(work, sex + "-story-stun.png"));
            view.FinishForcedBehaviour("StoryStun"); view.PlayStoryBehaviour("StoryWakeUp");
            for (int frame = 0; frame < 230; frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Need(notifications.Any(value => value.StartsWith("StoryStun:")) && notifications.Any(value => value.StartsWith("StoryWakeUp:")), "Original room enter/exit notifications");
            Capture(scene.Camera, target, view.Transform, Path.Combine(work, sex + "-story-wake.png"));
            Need(view.TrySetFadeAlpha(0), "Actual native skeleton accepts graph fade"); renderer.LateUpdateMesh();
            Need(view.GameObject.GetComponentsInChildren<MeshFilter>(true).Where(value => value.gameObject.activeInHierarchy && value.GetComponent<MeshRenderer>()?.enabled == true && value.sharedMesh && value.sharedMesh.vertexCount > 0)
                .SelectMany(value => value.sharedMesh.colors32).All(value => value.a == 0), "Global fade reaches real mesh vertices");
            view.TrySetFadeAlpha(1); renderer.LateUpdateMesh();
            Need(view.GameObject.GetComponentsInChildren<MeshFilter>(true).Where(value => value.gameObject.activeInHierarchy && value.GetComponent<MeshRenderer>()?.enabled == true).Any(value => value.sharedMesh && value.sharedMesh.colors32.Any(color => color.a > 0)), "Global fade restores native geometry");
            var config = ((Zjcs.Official.HomeEnvironmentTime.IHomeEnvironmentManager)environment).Config.Value;
            environment.HomeDateTime.Update(23 * 3600 - environment.HomeDateTime.GetHomeDayTime().GetSecondsSinceStartOfDay(config)); environment.Tick(Time.deltaTime);
            Need(view.GraphHost.NeedWearSleepCloth(), "Night and actual owned bed require original sleep clothes");
            hasBed = false; Need(!view.GraphHost.NeedWearSleepCloth(), "Unowned bed prevents sleep clothing"); hasBed = true;
            limited = true; Need(!view.GraphHost.NeedWearSleepCloth(), "Natural-time limit prevents sleep clothing"); limited = false;
            Vector3 outdoorBefore = view.Transform.position;
            view.FinishForcedBehaviour("StoryWakeUp");
            for (int frame = 0; frame < 1600 && !view.IsWearingSleepCloth(); frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Need(view.IsWearingSleepCloth(), "Natural original decision changes actual sleep clothing at night");
            view.PlayStoryBehaviour("Sleep"); bool sleeping = false; Vector3 before = outdoorBefore;
            for (int frame = 0; frame < 2400; frame++) {
                environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null;
                if (events.Any(value => value.EventName == "Quilt" && value.BoolParam) && animator.GetCurrentAnimatorClipInfo(0).Any(value => value.clip.name.StartsWith("home/sleep_", StringComparison.Ordinal))) { sleeping = true; break; }
            }
            Need(sleeping, "Original graph navigates the actual room and bed authoring then plays the native sleep clip; " + view.GraphHost.Blackboard.SelectedBehaviourId + " at " + view.Transform.position);
            Need(Vector3.Distance(before, view.Transform.position) > .5f, "Shared original movement/channel route reaches the bed for changing and sleeping");
            for (int frame = 0; frame < 180; frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Capture(scene.Camera, target, view.Transform, Path.Combine(work, sex + "-sleep.png"));
            view.FinishForcedBehaviour("Sleep");
            for (int frame = 0; frame < 600 && view.GraphHost.Blackboard.SelectedBehaviourId == "Sleep"; frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Need(events.Any(value => value.EventName == "Quilt" && !value.BoolParam), "Original normal sleep exit clears the bed quilt through its event bridge");
            view.PlayStoryBehaviour("PlayerReset");
            for (int frame = 0; frame < 400; frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Need(notifications.Any(value => value.StartsWith("Sleep:")) && notifications.Any(value => value.StartsWith("PlayerReset:")), "Sleep and decoration reset use the same orchestrator and event bridge");
            environment.HomeDateTime.Update(config.SecondsPerDay + 12 * 3600 - environment.HomeDateTime.GetHomeDayTime().GetSecondsSinceStartOfDay(config)); environment.Tick(Time.deltaTime);
            view.FinishForcedBehaviour("PlayerReset");
            for (int frame = 0; frame < 1600 && view.IsWearingSleepCloth(); frame++) { environment.Tick(Time.deltaTime); time.Tick(); view.Tick(Time.deltaTime); yield return null; }
            Need(!view.IsWearingSleepCloth(), "Natural original decision restores saved day appearance; " + view.GraphHost.Blackboard.SelectedBehaviourId + ", need=" + view.GraphHost.NeedWearSleepCloth() + ", time=" + environment.HomeDateTime);
            foreach (string name in JsonUtility.FromJson<HomePlayerGraphRuntime.Configuration>(Resources.Load<TextAsset>("Home/ActorGraphs/player-host").text).Grounds.Select(value => value.Name)) {
                ground = name; view.RefreshGraphBindings(); view.GraphHost.OnPostHomeChange();
                Need(view.GraphHost.Blackboard.CurrentSpaceId == "outdoor_ground", "Original selectable ground binding rebuild: " + name);
            }
            view.Dispose();
            profile.Reload(); Need(JsonUtility.ToJson(profile.Save) == saved, "Whole cold-read save is unchanged by graph/appearance/navigation");
            scene.Camera.targetTexture = null; target.Release(); Object.Destroy(target); Object.Destroy(parent);
            yield return null;
        }
        } finally { Time.captureFramerate = oldCapture; }
    }
    static void Capture(Camera camera, RenderTexture target, Transform actor, string path)
    {
        var renderers = actor.GetComponentsInChildren<MeshRenderer>(true).Where(value => value.enabled && value.GetComponent<MeshFilter>()?.sharedMesh?.vertexCount > 0).ToArray();
        Bounds bounds = renderers[0].bounds; foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
        camera.orthographicSize = Mathf.Max(bounds.extents.y * 1.4f, bounds.extents.x / camera.aspect * 1.4f);
        camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, -10); camera.Render();
        var old = RenderTexture.active; RenderTexture.active = target;
        var texture = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false); texture.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); texture.Apply();
        File.WriteAllBytes(path, texture.EncodeToPNG()); Object.Destroy(texture); RenderTexture.active = old;
    }
}
