using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Spine.Unity;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.NativeSpine;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.MapMonsterLoading;
using Zjcs.Official.MapMonsterPooling;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.StorySourceFade;
using Zjcs.Presentation.World;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class MapMonsterPoolingValidation
{
    const string Active = "Zjcs.MapMonsterPoolingValidation";
    static MapMonsterPoolingValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Original map monster pool validation").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned island validation project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static object Field(object owner, string name) => owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
    sealed class Lease : IDisposable { Action release; public Lease(Action release) { this.release = release; } public void Dispose() { var callback = release; release = null; callback?.Invoke(); } }
    sealed class Scheduler : IEntityPoolScheduler
    {
        public readonly List<Action> Ticks = new List<Action>();
        public IDisposable Subscribe(TimeSpan interval, Action callback)
        { Require(interval == TimeSpan.FromSeconds(2), "Original pool expiry cadence is retained"); Ticks.Add(callback); return new Lease(() => Ticks.Remove(callback)); }
        public void Fire() { foreach (var callback in Ticks.ToArray()) callback(); }
    }
    // Standalone component wiring is a boundary fixture, not a replacement for
    // the product's complete native entity prefab and ECViewDriver lifecycle.
    public sealed class SpriteListFixture : SpriteRendererList { void OnValidate() { } }
    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0; Application.logMessageReceived += Observe;
            var steps = Check();
            while (true)
            {
                bool more;
                try { more = steps.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return steps.Current;
            }
            Application.logMessageReceived -= Observe;
            Debug.Log("CURRENT_MAP_MONSTER_POOLING_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            var pipeline = GraphicsSettings.defaultRenderPipeline; var qualityPipeline = QualitySettings.renderPipeline;
            var nativePipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
            Require(nativePipeline, "The original native 2D pipeline is staged");
            GraphicsSettings.defaultRenderPipeline = nativePipeline; QualitySettings.renderPipeline = null;
            var light = new GameObject("Neutral native-material fixture light").AddComponent<Light2D>();
            light.lightType = Light2D.LightType.Global; light.color = Color.white; light.intensity = 1;
            var camera = new GameObject("Isolated original pool capture").AddComponent<Camera>();
            camera.orthographic = true; camera.orthographicSize = 5; camera.transform.position = new Vector3(0, 0, -20);
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.clear;
            var root = new GameObject("Owned original pool map root");
            var scheduler = new Scheduler(); var scope = new NativeMapMonsterPoolScope(root.transform, scheduler, false);
            var owner = new GameObject("Source loader boundary owner"); owner.SetActive(false); owner.transform.SetParent(root.transform, false);
            var controller = owner.AddComponent<AnimationController>();
            var sprites = owner.AddComponent<SpriteListFixture>();
            sprites.mySpriteList = new List<SpriteRenderer>(); sprites.FadeInCompleteActiveGO = new List<GameObject>();
            typeof(SpriteRendererList).GetField("mFordingSpriteList", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(sprites, new List<FordingSpriteRenderer>());
            var slot = new GameObject("Source model slot").transform; slot.SetParent(owner.transform, false);
            var loader = owner.AddComponent<MapMonsterLoader>(); loader.Slot = slot; loader.SpriteRendererList = sprites;
            loader.ShadowPrefab = Resources.Load<GameObject>("World/Monsters/MonsterShadow");
            Require(loader.ShadowPrefab, "The actual current MonsterShadow prefab is packaged");
            typeof(MapMonsterLoader).GetField("mSkeletonFollower", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(loader, new List<BaseSkeletonFollower>());
            loader.Configure(scope.Handler, NativeSpineMapMonsterFadeRenderer.Bind); owner.SetActive(true);
            loader.Load(3206);
            var model = (GameObject)Field(loader, "mMonsterGo"); var shadow = (GameObject)Field(loader, "mShadowGo");
            var skeleton = model.GetComponent<SkeletonMecanim>();
            Require(model && shadow && skeleton && skeleton.valid && controller.myAnimator == model.GetComponent<Animator>(),
                "Original loader borrows the real boar and actual source shadow, then binds its animator");
            var appearance = ((IDictionary)Field(scope, "appearances")).Values.Cast<NativeSpineAppearanceBindings>().Single();
            float deadline = Time.realtimeSinceStartup + 30;
            while (appearance.OpenTextureHandles == 0 || !model.GetComponent<MeshFilter>().sharedMesh)
            { scope.Tick(); Require(Time.realtimeSinceStartup < deadline && failure == null, "The pooled native model loads original textures: " + failure); yield return null; }
            for (int i = 0; i < 4; i++) { scope.Tick(); yield return null; }
            Require(shadow.GetComponent<SkeletonRendererFollower>().SkeletonAnimation != null && sprites.mySpriteList.Count > 0,
                "The real source shadow follows the real native boar shadow bone");
            var renderer = model.GetComponent<MeshRenderer>();
            camera.orthographicSize = Math.Max(renderer.bounds.size.y / 2, renderer.bounds.size.x / (2 * (608f / 1080))) * 1.15f;
            camera.transform.position = renderer.bounds.center + new Vector3(0, 0, -20);
            var output = new RenderTexture(608, 1080, 24, RenderTextureFormat.ARGB32); output.Create();
            var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false); var previous = RenderTexture.active;
            camera.targetTexture = output;
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = output });
            RenderTexture.active = output; pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
            var visible = pixels.GetPixels32();
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-pooled-monster-3206.png"), pixels.EncodeToPNG());
            shadow.SetActive(false);
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = output });
            pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply(); var withoutShadow = pixels.GetPixels32();
            int shadowPixels = visible.Where((color, index) => !color.Equals(withoutShadow[index])).Count();
            Require(shadowPixels > 10, "The actual source shadow contributes rendered pixels: " + shadowPixels); shadow.SetActive(true);
            Require(visible.Count(color => color.a > 10 && Mathf.Max(color.r, color.g, color.b) - Mathf.Min(color.r, color.g, color.b) > 25) > 1000,
                "The pooled native boar contributes actual colored rendered pixels");
            camera.targetTexture = null; RenderTexture.active = previous; output.Release(); Object.Destroy(output); Object.Destroy(pixels);
            loader.Release(); Require(!model.activeInHierarchy && !shadow.activeInHierarchy && sprites.mySpriteList.Count == 0, "Source release returns both model and shadow to inactive pools");
            loader.Load(3206); Require(ReferenceEquals(model, Field(loader, "mMonsterGo")) && ReferenceEquals(shadow, Field(loader, "mShadowGo")) && scope.OpenPrefabHandles == 1,
                "Reborrowing reuses both original instances and retains one prefab request");
            loader.Release();
            float oldScale = Time.timeScale, oldMaximum = Time.maximumDeltaTime;
            float returnedAt = Time.time; deadline = Time.realtimeSinceStartup + 15;
            Time.timeScale = 100; Time.maximumDeltaTime = 10;
            while (Time.time - returnedAt < 61)
            { Require(Time.realtimeSinceStartup < deadline && failure == null, "Only the isolated test clock advances to the original expiry: " + failure); scope.Tick(); yield return null; }
            Time.timeScale = oldScale; Time.maximumDeltaTime = oldMaximum;
            scheduler.Fire(); yield return null; yield return null;
            Require(!model && !shadow && scope.OpenPrefabHandles == 1,
                "The original 60-second expiry destroys idle instances while retaining the prefab cache");
            loader.Load(3206); model = (GameObject)Field(loader, "mMonsterGo"); shadow = (GameObject)Field(loader, "mShadowGo");
            Require(model && shadow, "Original pools recreate native instances after idle expiry");
            typeof(MapMonsterLoadHandler).GetMethod("OnLowMemory", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(scope.Handler, null);
            yield return null;
            Require(model && model.activeInHierarchy && shadow && scope.OpenPrefabHandles == 1,
                "Low-memory cleanup preserves borrowed native models and their prefab request");
            loader.Release(); scope.Dispose(); Object.Destroy(root); Object.Destroy(camera.gameObject); Object.Destroy(light.gameObject);
            yield return null; yield return null; yield return null;
            GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = qualityPipeline;
            Require(scope.OpenPrefabHandles == 0 && scheduler.Ticks.Count == 0 && appearance.OpenTextureHandles == 0 && appearance.OpenAssetHandles == 0,
                "Map exit releases outstanding prefab requests, timer subscriptions and every native appearance lease");
            Require(failure == null, "Source pool lifecycle runs without a runtime failure: " + failure);
            Debug.Log("CURRENT_MAP_MONSTER_POOLING_RENDERED shadowPixels=" + shadowPixels);
        }
    }
}
