#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.HomeAirship;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Official.HomeAirship;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class AirshipBannerVisualProbe
{
    private const string Key = "AirshipBannerVisualProbe.Active";
    static AirshipBannerVisualProbe()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("AirshipBannerVisualProbe").AddComponent<AirshipBannerVisualRunner>();
        };
    }
    public static void Run()
    {
        SessionState.SetBool(Key, true);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error, int checks)
    {
        SessionState.EraseBool(Key);
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "banner-result.json"),
            Newtonsoft.Json.JsonConvert.SerializeObject(new { passed = error == null, checks, error = error?.ToString(), scope = "native-resources" }));
        if (error != null) Debug.LogException(error);
        else Debug.Log("AIRSHIP_BANNER_NATIVE_RENDER_PASSED: " + checks);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class AirshipBannerVisualRunner : MonoBehaviour
{
    [Serializable] private sealed class Data { public string manifest; public Row[] rows; }
    [Serializable] private sealed class Row { public string name, location, key, text, entryPrefabPath; public int entryType, id; public bool localized, hasEntry; }
    private int errors, checks;
    private void Require(bool met, string message)
    {
        if (!met) throw new InvalidOperationException(message);
        Debug.Log("BANNER_CHECK(" + (++checks) + "): " + message);
    }
    private void Observe(string message, string trace, LogType type)
    {
        if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++;
    }
    private sealed class LanguageSprites : IWorldLanguageSpriteServices
    {
        internal readonly HashSet<WorldMultiLanguageSpriteRenderer> Registered = new HashSet<WorldMultiLanguageSpriteRenderer>();
        internal int Loads, Releases;
        internal OfflineHomeAirshipBannerAssets Assets;
        public string CurrentLanguage => "zh_CN";
        public void Register(WorldMultiLanguageSpriteRenderer item) => Registered.Add(item);
        public void Unregister(WorldMultiLanguageSpriteRenderer item) => Registered.Remove(item);
        public IWorldLanguageSpriteHandle LoadSprite(string path)
        {
            var sprite = Assets.FindLanguageSprite(path);
            if (!sprite) throw new InvalidOperationException("Original Chinese sprite is missing: " + path);
            Loads++; return new Handle { Result = sprite, Owner = this };
        }
        private sealed class Handle : IWorldLanguageSpriteHandle
        {
            public Sprite Result { get; set; }
            internal LanguageSprites Owner;
            public void Release(bool unload) => Dispose();
            public void Dispose() { if (Owner != null) { Owner.Releases++; Owner = null; } }
        }
    }
    private OfflineHomeAirshipConfiguration WithEntries(Action<Newtonsoft.Json.Linq.JArray> mutate)
    {
        var source = Newtonsoft.Json.Linq.JObject.Parse(Resources.Load<TextAsset>("Home/Airship/airship-config").text);
        mutate((Newtonsoft.Json.Linq.JArray)source["tables"]["activity_entry"]);
        var type = typeof(OfflineHomeAirshipConfiguration);
        var payload = JsonUtility.FromJson(source.ToString(), type.GetNestedType("Data", System.Reflection.BindingFlags.NonPublic));
        return (OfflineHomeAirshipConfiguration)Activator.CreateInstance(type,
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic,
            null, new[] { payload }, null);
    }
    private void CheckEntryEligibility(OfflineHomeAirshipConfiguration config)
    {
        Require(config.MatchActivity(18, 202) == null && config.BannerPrefabPath(18, 202) != null,
            "The unused 202 banner resource never creates a preview entry");
        Require(config.MatchActivity(0, 0) == null && config.ActivityEntryPrefabPath(0, 0) == null,
            "Unknown activity keys cannot create an entry");
        var hidden = WithEntries(entries => entries[0]["IsShow"] = false);
        Require(hidden.MatchActivity(7, 0) == null && hidden.ActivityEntryPrefabPath(7, 0) == null
            && hidden.MatchActivity(18, 100) != null && hidden.BannerPrefabPath(7, 0) != null,
            "The official hidden-entry flag suppresses eligibility without deleting resources or other entries");
        var absent = WithEntries(entries => entries.Clear());
        Require(absent.MatchActivity(7, 0) == null && absent.MatchActivity(18, 100) == null,
            "A banner catalog alone cannot create any activity entry");
        bool duplicateRejected = false;
        try { WithEntries(entries => entries.Add(entries[0].DeepClone())); }
        catch (System.Reflection.TargetInvocationException error) { duplicateRejected = error.InnerException is InvalidOperationException; }
        Require(duplicateRejected, "Reject ambiguous duplicate activity entry configuration");
    }
    private IEnumerator Start()
    {
        Application.runInBackground = true; AudioListener.volume = 0;
        Application.logMessageReceived += Observe;
        var stack = new Stack<IEnumerator>(); stack.Push(Check());
        while (stack.Count > 0) {
            bool more = false; Exception failure = null;
            try { more = stack.Peek().MoveNext(); } catch (Exception error) { failure = error; }
            if (failure != null) { Application.logMessageReceived -= Observe; AirshipBannerVisualProbe.Finish(failure, checks); yield break; }
            if (!more) { stack.Pop(); continue; }
            if (stack.Peek().Current is IEnumerator nested) stack.Push(nested);
            else yield return stack.Peek().Current;
        }
        Application.logMessageReceived -= Observe;
        AirshipBannerVisualProbe.Finish(errors == 0 ? null : new Exception("Unity errors: " + errors), checks);
    }
    private IEnumerator Check()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var data = JsonUtility.FromJson<Data>(File.ReadAllText(Path.Combine(work, "banner-probe-input.json")));
        Require(!string.IsNullOrEmpty(data.manifest) && data.rows.Length == 5, "Use five current official banner records and verified language results");
        var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        Require(pipeline, "Load the native rendering pipeline");
        GraphicsSettings.renderPipelineAsset = pipeline; QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("BannerGlobalLight").AddComponent<Light2D>();
        light.lightType = Light2D.LightType.Global; light.intensity = 1;
        var config = OfflineHomeAirshipConfiguration.LoadDefault();
        CheckEntryEligibility(config);
        var assets = OfflineHomeAirshipBannerAssets.LoadDefault();
        var fontService = OfflineHomeHudAssets.LoadDefault().CreateFontService();
        try
        {
        using (var loader = new HomeNativePrefabLoader())
        {
            fontService.Initialize();
            foreach (var row in data.rows)
            {
                var entry = config.MatchActivity(row.entryType, row.id);
                Require(config.BannerPrefabPath(row.entryType, row.id) == row.location,
                    "Current configuration matches the original resource address: " + row.name);
                string entryPath = config.ActivityEntryPrefabPath(row.entryType, row.id);
                Require((entry != null) == row.hasEntry && (row.hasEntry ? entryPath == row.entryPrefabPath
                        : entryPath == null && string.IsNullOrEmpty(row.entryPrefabPath)),
                    "Only configured and visible native activity entries can match: " + row.name);
                using (var first = loader.LoadPrefab(row.location))
                using (var second = loader.LoadPrefab(row.location))
                {
                    Require(first.Result && first.Result == second.Result, "Original resource leases share the verified prefab: " + row.name);
                    var stage = new GameObject("InactiveBannerStage"); stage.SetActive(false);
                    var instance = Instantiate(first.Result, stage.transform, false);
                    Require(instance.GetComponentsInChildren<Component>(true).All(item => item), "All original banner components bind: " + row.name);
                    var languages = new LanguageSprites { Assets = assets };
                    foreach (var sprite in instance.GetComponentsInChildren<WorldMultiLanguageSpriteRenderer>(true)) sprite.Services = languages;
                    using (var fonts = new SystemMessageFontBinding(instance))
                    {
                        foreach (var text in instance.GetComponentsInChildren<TMP_Text>(true)) fontService.SetupFont(text.font);
                        foreach (var text in instance.GetComponentsInChildren<WorldMultiLanguageText>(true))
                            text.Localizer = key => assets.TryGetTitle(key, out string localizedValue) ? localizedValue : key;
                        var item = instance.GetComponentInChildren<AirshipActivityBannerItem>(true);
                        Require(item, "Bind the original activity banner controller: " + row.name);
                        // Probe every retained payload, including the unused 202
                        // banner. This resource probe never registers an activity.
                        item.Init(new AirshipActivityEntry { EntryType = row.entryType, ActivityId = row.id });
                        stage.SetActive(true);
                        yield return null; yield return null; yield return null;
                        var title = instance.GetComponentsInChildren<WorldMultiLanguageText>(false).Single(text => text.myKey == row.key);
                        var rendered = title.GetComponent<TMP_Text>(); rendered.ForceMeshUpdate();
                        Require(assets.TryGetTitle(row.key, out string value) == row.localized
                            && (row.localized ? value == row.text : assets.IsMissingTitle(row.key)),
                            "Runtime language catalog preserves source availability: " + row.name);
                        Require(rendered.text == row.text && rendered.textInfo.characterCount > 0,
                            "Render the exact original " + (row.localized ? "Chinese title: " : "missing-key result: ") + row.name);
                        Require(rendered.textInfo.characterInfo.Take(rendered.textInfo.characterCount).All(character =>
                            char.IsWhiteSpace(character.character) || character.textElement != null && character.textElement.glyph != null
                                && character.textElement.unicode == character.character),
                            "Original Chinese title binds actual glyphs: " + row.name);
                        Require(languages.Registered.Count == (row.name == "SimpleSunnyItemPreview" ? 2 : 0)
                            && languages.Loads == languages.Registered.Count, "Bind original dynamic Chinese images: " + row.name);
                        var renderers = instance.GetComponentsInChildren<Renderer>(false);
                        Require(renderers.Length > 0 && renderers.All(renderer => renderer.sharedMaterials.All(material => material && material.shader && material.shader.isSupported)),
                            "Original banner materials use supported shaders: " + row.name);
                        Bounds bounds = renderers[0].bounds;
                        foreach (var renderer in renderers) bounds.Encapsulate(renderer.bounds);
                        var camera = new GameObject("BannerCamera").AddComponent<Camera>();
                        camera.orthographic = true; camera.orthographicSize = Mathf.Max(bounds.extents.y, bounds.extents.x / 2.5f, .1f) * 1.2f;
                        camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, -20);
                        camera.nearClipPlane = .01f; camera.farClipPlane = 100;
                        camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.clear;
                        var target = new RenderTexture(800, 320, 24); target.Create(); camera.targetTexture = target;
                        camera.Render();
                        var previous = RenderTexture.active; RenderTexture.active = target;
                        var frame = new Texture2D(800, 320, TextureFormat.RGBA32, false);
                        frame.ReadPixels(new Rect(0, 0, 800, 320), 0, 0); frame.Apply(); RenderTexture.active = previous;
                        Require(frame.GetPixels32().Any(pixel => pixel.a > 0 && (pixel.r > 0 || pixel.g > 0 || pixel.b > 0)), "Actual native rendering contains visible pixels: " + row.name);
                        File.WriteAllBytes(Path.Combine(work, row.name + ".png"), frame.EncodeToPNG());
                        camera.targetTexture = null; target.Release(); Destroy(frame); Destroy(target); Destroy(camera.gameObject);
                        Destroy(stage); yield return null; yield return null;
                        Require(languages.Registered.Count == 0 && languages.Releases == languages.Loads, "Release the original language image registrations and handles: " + row.name);
                    }
                }
            }
        }
        }
        finally { fontService.Dispose(); }
        Require(errors == 0, "No Unity errors during native banner loading and rendering");
    }
}
#endif
