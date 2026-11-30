#if UNITY_EDITOR
using System;
using System.Collections;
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
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class HomeNpcNativeValidation
{
    const string Key = "Zjcs.HomeNpcNativeValidation";
    static HomeNpcNativeValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Original native Home NPC validation").AddComponent<HomeNpcNativeRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Original Home NPC validation exceeded its deadline"));
        };
    }
    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if (!Path.GetFullPath(Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned isolated Unity project required");
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error != null) Debug.LogException(error);
        else Debug.Log("HOME_NPC_NATIVE_PASSED: original hierarchy, full native timelines, Home controller, native appearance and texture ownership, real animation/rendering and lazy callback cache/lifetime.");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class HomeNpcNativeRunner : MonoBehaviour
{
    Exception loggedError;
    void OnEnable() => Application.logMessageReceived += OnLog;
    void OnDisable() => Application.logMessageReceived -= OnLog;
    void OnLog(string message, string stack, LogType type)
    {
        if (loggedError == null && (type == LogType.Error || type == LogType.Exception || type == LogType.Assert))
            loggedError = new InvalidOperationException(message + "\n" + stack);
    }
    IEnumerator Start()
    {
        var checks = Check();
        while (true)
        {
            object next;
            try { if (!checks.MoveNext()) break; next = checks.Current; }
            catch (Exception error) { HomeNpcNativeValidation.Finish(error); yield break; }
            yield return next;
        }
        HomeNpcNativeValidation.Finish(loggedError);
    }
    IEnumerator Check()
    {
        AudioListener.volume = 0;
        Application.runInBackground = true;
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline;
        QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("Validation light").AddComponent<Light2D>();
        light.lightType = Light2D.LightType.Global;
        light.intensity = 1;
        var camera = new GameObject("Validation render camera").AddComponent<Camera>();
        camera.orthographic = true;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.06f, .08f, .1f, 1);
        camera.nearClipPlane = .01f; camera.farClipPlane = 100;
        camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        const string folder = "Assets/Official/Home/NpcModels/";
        var catalog = AssetDatabase.LoadAssetAtPath<NativeSpineAppearanceCatalog>(folder + "HomeNpcAppearanceCatalog.asset");
        Require(catalog && catalog.Config && catalog.Textures.Length > 0, "Original NPC appearance catalog is complete");
        var managerConfig = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
        using var manager = new AppearanceAssetManager(managerConfig, _ => new Subscription());
        using var bindings = new NativeSpineAppearanceBindings(catalog, manager);
        var stage = new GameObject("Inactive native model stage"); stage.SetActive(false);
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(folder + "Prefabs/Appearance/Npc/8402/HomeNpcModel_8402.prefab");
        Require(prefab, "Original Home NPC prefab is bound");
        var instance = Instantiate(prefab, stage.transform, false);
        foreach (var lite in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(bindings);
        Require(instance.GetComponentsInChildren<MonoBehaviour>(true).All(value => value), "Every original component has a real script");
        var renderer = instance.GetComponentInChildren<SkeletonMecanim>(true);
        var bridge = instance.GetComponentInChildren<NativeSpineAppearanceAdapter>(true);
        var lazy = instance.GetComponentInChildren<SpineLazyAnimLoad>(true);
        var application = instance.GetComponent<Zjcs.Official.StoryAnimation.AnimationController>();
        Require(renderer && bridge && lazy && application && !application.InitOnAwake,
            "Home-specific component identities and application initialization policy survive binding");
        stage.SetActive(true); yield return null; yield return null;
        Require(renderer.valid && bridge.Source == renderer && renderer.Skeleton.Data.Animations.Count >= 945,
            "The shared complete native NPC skeleton initializes");
        Require(renderer.GetComponent<AppearanceRendererLite>().SkeletonRenderer == bridge,
            "Original appearance controller uses the shared SDK bridge");
        Require(lazy.LazyLoadSpineType == SpineLazyAnimLoad.ELazyLoadSpineType.SkeletonMecanim && lazy.SplitBinarySo,
            "Original lazy branch and split metadata are preserved");
        var translator = renderer.Translator;
        Require(translator.GetAnimationDelegate != null, "Original Start registers the lazy lookup callback");
        var animator = renderer.GetComponent<Animator>();
        Require(animator.runtimeAnimatorController.name == "Npc_8402_Controller", "The actual Home controller is retained");
        var clip = animator.runtimeAnimatorController.animationClips.First(value => renderer.Skeleton.Data.FindAnimation(value.name) != null);
        var expected = renderer.Skeleton.Data.FindAnimation(clip.name);
        int hash = clip.name.GetHashCode();
        translator.AnimationTable.Remove(hash);
        var get = translator.GetType().GetMethod("GetAnimation", BindingFlags.Instance | BindingFlags.NonPublic);
        Require(ReferenceEquals(get.Invoke(translator, new object[] { clip }), expected)
            && ReferenceEquals(translator.AnimationTable[hash], expected), "A genuine translator miss resolves and caches the original timeline");
        foreach (string state in new[] { "Idle_01", "appear_01", "disappear_01" })
        {
            animator.Play(state, 0, .35f); animator.Update(0);
            Require(animator.GetCurrentAnimatorStateInfo(0).IsName(state), "The source controller enters " + state);
            renderer.Update(.02f); renderer.LateUpdate(); bridge.UpdateAnimationAndMesh();
            yield return null;
            var mesh = renderer.GetComponent<MeshFilter>().sharedMesh;
            Require(mesh && mesh.vertexCount > 0 && mesh.triangles.Length > 0, "Original " + state + " produces real animated attachment geometry");
            Capture(camera, renderer.GetComponent<MeshRenderer>().bounds, "home-npc-8402-" + state + ".png");
        }
        Require(bindings.OpenTextureHandles > 0 && renderer.GetComponent<AppearanceRendererLite>().GetIndependentMaterials().Length > 0,
            "The native appearance loader owns the authored resolution textures and independent materials");
        Destroy(stage); yield return null; yield return null;
        Require(translator.GetAnimationDelegate == null && bindings.OpenAssetHandles == 0 && bindings.OpenTextureHandles == 0,
            "Destroy unregisters animation callback and releases all appearance resource handles");
        Destroy(managerConfig);
    }
    static void Capture(Camera camera, Bounds bounds, string filename)
    {
        camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, -10);
        camera.orthographicSize = Mathf.Max(bounds.size.y, bounds.size.x * 1080f / 608f) * .65f;
        var target = new RenderTexture(608, 1080, 24); target.Create(); camera.targetTexture = target; camera.Render();
        var prior = RenderTexture.active;
        var image = new Texture2D(608, 1080, TextureFormat.RGBA32, false);
        try
        {
            RenderTexture.active = target; image.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); image.Apply();
            Color32 background = image.GetPixels32()[0];
            Require(image.GetPixels32().Count(value => Math.Abs(value.r - background.r) + Math.Abs(value.g - background.g) + Math.Abs(value.b - background.b) > 30) > 500,
                "The actual GPU render contains the original NPC");
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), filename), image.EncodeToPNG());
        }
        finally { RenderTexture.active = prior; camera.targetTexture = null; target.Release(); Destroy(target); Destroy(image); }
    }
    sealed class Subscription : IDisposable { public void Dispose() { } }
    static void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
}
#endif
