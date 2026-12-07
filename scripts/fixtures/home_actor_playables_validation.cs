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
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeActorGraphs;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Object = UnityEngine.Object;

public static class HomeActorPlayablesValidation
{
    const string Key = "Zjcs.HomeActorPlayablesValidation";
    static bool started; static int checks, errors;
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
    static void Observe(string message, string trace, LogType kind) { if (kind == LogType.Error || kind == LogType.Exception || kind == LogType.Assert) errors++; }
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
        started = true; new GameObject("Original Home graph playables").AddComponent<Runner>().StartCoroutine(Verify());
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
        if (stack.Count == 0 && errors == 0) { Debug.Log("HOME_ACTOR_PLAYABLES_PASSED: " + checks + " checks; complete real graph resources, original native sequences/particles, actual saved male/female source actors, hide/show timing, pooled reuse, cleanup and unchanged saves. Formal actor graph orchestration remains separate."); SessionState.SetInt(Key + ".result", 0); }
        EditorApplication.isPlaying = false;
    }
    static IEnumerator Steps()
    {
        int priorCaptureFramerate = Time.captureFramerate;
        Time.captureFramerate = 60;
        try
        {
        AudioListener.volume = 0; Application.runInBackground = true;
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var assets = HomeActorPlayableAssets.Load();
        Need(assets.Prefabs.Length == 5, "All exact original graph GameObject identities are bound");
        using var graphs = HomeActorGraphCatalog.Load();
        var nodes = graphs.GraphKeys.SelectMany(key => graphs.Load(key).nodes).OfType<ActionPlayableNode>().ToArray();
        Need(graphs.GraphKeys.Count() == 68, "Every original graph loads with real resources and no placeholder GameObjects");
        foreach (var binding in assets.Prefabs)
        {
            Need(nodes.Any(node => node.PlayablePrefab == binding.Prefab), "Original graph resolves the exact native prefab object: " + binding.Name);
            Need(binding.Prefab.GetComponentsInChildren<MonoBehaviour>(true).All(component => component), "Every original native component is bound: " + binding.Name);
            Need(binding.Prefab.GetComponent<MyPlayableSequence>() && binding.Prefab.GetComponentsInChildren<ParticleSystem>(true).Length > 0,
                "Complete original sequence and particle hierarchy: " + binding.Name);
        }
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("Original actor validation light").AddComponent<Light2D>(); light.lightType = Light2D.LightType.Global;
        var camera = new GameObject("Original actor validation camera").AddComponent<Camera>();
        camera.orthographic = true; camera.backgroundColor = new Color(.06f, .08f, .1f, 1); camera.clearFlags = CameraClearFlags.SolidColor;
        camera.nearClipPlane = .01f; camera.farClipPlane = 100; camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        var target = new RenderTexture(720, 1280, 24); target.Create(); camera.targetTexture = target;
        var parent = new GameObject("Native source actors and shared playable owner");
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var config = Resources.Load<AppearanceConfig>("Combat/SceneAppearance/AppearanceConfig");
        var resolver = new ProfessionAppearanceResolver(tables);
        var slots = new ProfileSlotCatalog(Path.Combine(work, "profiles"));
        using var resources = new OfflineProfessionBattlePlayerResources();
        using var playables = new OfflineBattleNativePlayableScope(parent.transform, null);
        foreach (int sex in new[] { 0, 1 })
        {
            string slot = slots.CreateSlot(); var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            var defaults = resolver.BuildDefaultAppearanceData(config, (Sex)sex, Profession.None);
            Need(profile.ApplyCharacterMutation(player => {
                player.CharacterCreated = true; player.CharacterName = "原生家园"; player.Wardrobe.Sex = sex;
                foreach (var pair in defaults.SkinMap) player.Wardrobe.BaseSkins.Add(new OfflineAppearanceSkin { Type = (int)pair.Key, Id = pair.Value.SkinId });
                foreach (var pair in defaults.DyeMap) player.Wardrobe.Dyes.Add(new OfflineAppearanceDye { Type = (int)pair.Key, ColorId = pair.Value.ColorId,
                    Hue = pair.Value.Hsv.H, Saturation = pair.Value.Hsv.S, Value = pair.Value.Hsv.V });
            }, "native-playables:create").IsApplied, "Actual isolated saved source character");
            string saved = JsonUtility.ToJson(profile.Save);
            using var playerView = resources.CreateHome(parent.transform, 10001 + sex, () => profile.Save.Player, _ => null);
            var source = playerView.Actor.Root; source.transform.localScale = Vector3.one * .4f; source.transform.localPosition = new Vector3(3, -2, 0);
            playerView.Actor.Renderer.UpdateAnimationAndMesh(); yield return null;
            var renderers = source.GetComponentsInChildren<MeshRenderer>().Where(renderer => renderer.enabled && renderer.GetComponent<MeshFilter>()?.sharedMesh?.vertexCount > 0).ToArray();
            Need(renderers.Length > 0, "Actual original Home actor geometry exists");
            Bounds bounds = renderers[0].bounds; foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
            camera.orthographicSize = Mathf.Max(bounds.extents.y * 2.2f, bounds.extents.x / camera.aspect * 2.2f);
            camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, -10);
            foreach (var binding in assets.Prefabs)
            {
                bool appear = binding.Name.EndsWith("_appear", StringComparison.Ordinal);
                bool disappear = binding.Name.EndsWith("_disappear", StringComparison.Ordinal);
                source.SetActive(!appear);
                var node = nodes.First(value => value.PlayablePrefab == binding.Prefab);
                var sequence = playables.Play(node.PlayablePrefab, source, null);
                Need(sequence && sequence.mySource == source && sequence.myTarget == null, "Real manager keeps graph source/target arguments, including pooled reuse");
                // The original MyPlayable intentionally advances zero time on
                // its creation frame. Sample subsequent real engine frames.
                yield return null;
                float elapsed = 0; int particles = 0;
                while (elapsed < .35f)
                {
                    float delta = Time.deltaTime; resources.Update(); playables.Tick(delta); playables.LateTick(); elapsed += delta;
                    yield return null;
                    particles = Math.Max(particles, sequence.GetComponentsInChildren<ParticleSystem>(true).Sum(system => system.particleCount));
                }
                Need(!appear || source.activeSelf, "Original appear sequence reveals the actual source actor after its configured delay: " + Describe(sequence, source));
                Need(!disappear || !source.activeSelf, "Original disappear sequence hides the actual source actor after its configured delay: " + Describe(sequence, source));
                Need(appear || disappear || source.activeSelf, "Cross-dressing keeps the actual source actor visible");
                Need(particles > 0, "Original authored particles emit on the real source actor: " + binding.Name);
                Capture(camera, target, Path.Combine(work, sex + "-" + binding.Name + ".png"));
                while (sequence.gameObject.activeInHierarchy && elapsed < 10f)
                {
                    float delta = Time.deltaTime; resources.Update(); playables.Tick(delta); playables.LateTick(); elapsed += delta; yield return null;
                }
                Need(!sequence.gameObject.activeInHierarchy, "Original native sequence completes and returns to its manager pool");
                source.SetActive(true);
                Need(JsonUtility.ToJson(profile.Save) == saved, "Native effects do not mutate the saved character");
            }
            profile.Reload(); Need(JsonUtility.ToJson(profile.Save) == saved, "Native effect playback preserves the entire cold-read save");
        }
        playables.RemoveAllPlayable(true); playables.ForceReleaseObjectPool(); yield return null;
        Need(parent.GetComponentsInChildren<MyPlayable>(true).Length == 0, "Shared native manager releases all pooled sequence leaves");
        camera.targetTexture = null; target.Release(); Object.Destroy(target); Object.Destroy(parent);
        }
        finally { Time.captureFramerate = priorCaptureFramerate; }
    }
    static string Describe(MyPlayable sequence, GameObject source)
        => sequence.name + " source=" + source.activeSelf + " components=" + string.Join(",", source.GetComponents<Component>().Select(value => value.GetType().FullName))
            + " leaves=" + string.Join(";", sequence.GetComponentsInChildren<MyPlayable>(true).Select(value => value.name + ":" + value.myStatus
                + ":time=" + value.Time + ":apply=" + (value.myApplyComponent ? value.myApplyComponent.GetType().FullName + "/" + value.myApplyComponent.name : "null")
                + ":data=" + JsonUtility.ToJson(value)));
    static void Capture(Camera camera, RenderTexture target, string path)
    {
        camera.Render(); var prior = RenderTexture.active; var image = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        try
        {
            RenderTexture.active = target; image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); image.Apply();
            var pixels = image.GetPixels32(); var background = pixels[0];
            Need(pixels.Count(value => Math.Abs(value.r-background.r)+Math.Abs(value.g-background.g)+Math.Abs(value.b-background.b) > 30) > 100,
                "Actual render contains the authored actor effect");
            File.WriteAllBytes(path, image.EncodeToPNG());
        }
        finally { RenderTexture.active = prior; Object.Destroy(image); }
    }
}
