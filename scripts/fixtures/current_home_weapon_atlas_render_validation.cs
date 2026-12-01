using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Spine;
using Spine.Unity;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.NativeSpine;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

public static class CurrentHomeWeaponAtlasRenderValidation
{
    const string Pending = "CurrentHomeWeaponAtlasRenderValidation.Pending";
    const string Folder = "Assets/Official/Home/WeaponParts/";
    static IEnumerator running;
    static double deadline;
    static string error;
    static string Work => Environment.GetEnvironmentVariable("ZJCS_APPEARANCE_ATLAS_VALIDATION_DIR");
    [InitializeOnLoadMethod] static void Install()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Pending, false))
                EditorApplication.delayCall += Begin;
        };
        if (EditorApplication.isPlaying && SessionState.GetBool(Pending, false)) EditorApplication.delayCall += Begin;
    }
    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Pending, true); EditorApplication.EnterPlaymode();
    }
    static void Begin()
    {
        if (!SessionState.GetBool(Pending, false)) return;
        SessionState.SetBool(Pending, false); error = null;
        Application.logMessageReceived += Error;
        running = Steps(); deadline = EditorApplication.timeSinceStartup + 240;
        EditorApplication.update += Advance;
    }
    static void Error(string message, string stack, LogType type)
    { if ((type == LogType.Error || type == LogType.Exception) && error == null) error = message; }
    static void Advance()
    {
        try
        {
            if (EditorApplication.timeSinceStartup > deadline) throw new TimeoutException("Current weapon atlas render timed out");
            if (running.MoveNext()) return;
            if (error != null) throw new Exception("Current weapon runtime error: " + error);
            EditorApplication.update -= Advance; Application.logMessageReceived -= Error;
            EditorApplication.Exit(0);
        }
        catch (Exception failure)
        {
            EditorApplication.update -= Advance; Application.logMessageReceived -= Error;
            Debug.LogException(failure); EditorApplication.Exit(1);
        }
    }
    sealed class Subscription : IDisposable { public void Dispose() { } }
    sealed class Animations : IHomeWeaponAnimationBindings
    {
        public Spine.Animation GetOrLoadSpineAnimation(ISkeletonComponent component, string name)
            => component.SkeletonDataAsset.GetSkeletonData(true).FindAnimation(name);
        public void UpdateAnimation(SkeletonRenderer renderer) => renderer.GetComponent<NativeSpineAppearanceAdapter>().UpdateAnimationAndMesh();
        public void UpdateAnimation(SkeletonGraphic graphic) { graphic.ApplyAnimation(); graphic.UpdateMesh(); }
    }
    static void Require(bool condition, string message) { if (!condition) throw new Exception(message); }
    static IEnumerator Steps()
    {
        var catalog = AssetDatabase.LoadAssetAtPath<NativeSpineAppearanceCatalog>(Folder + "HomeWeaponAppearanceCatalog.asset");
        Require(catalog && catalog.Config, "Current weapon appearance catalog is missing");
        const string pipeline = "Assets/Official/World/Map/13/NativePipeline";
        foreach (string guid in AssetDatabase.FindAssets("t:ScriptableObject", new[] { pipeline }))
            foreach (var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))
                if (asset is ScriptableObject) ResourceReloader.ReloadAllNullIn(asset, "Packages/com.unity.render-pipelines.universal");
        GraphicsSettings.renderPipelineAsset = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(pipeline + "/UniversalRenderPipeline.asset");
        int cases = 0;
        foreach (string name in new[] { "pWeapon_100_G_007", "sWeapon_22_015" })
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Folder + "Prefabs/Appearance/PlayerPart/" + name + "/" + name + "_Home.prefab");
            Require(prefab, "Current weapon prefab is missing: " + name);
            var config = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
            var manager = new AppearanceAssetManager(config, _ => new Subscription());
            var bindings = new NativeSpineAppearanceBindings(catalog, manager);
            var host = new GameObject("Current actual weapon " + name); host.SetActive(false);
            var instance = Object.Instantiate(prefab, host.transform, false);
            foreach (var node in instance.GetComponentsInChildren<Transform>(true))
                Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject) == 0, "Current weapon has an unbound script");
            foreach (var lite in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(bindings);
            foreach (var side in instance.GetComponentsInChildren<AppearancePartSideSwitcher>(true)) side.AnimationBindings = new Animations();
            var renderer = instance.GetComponentInChildren<SkeletonAnimation>(true);
            Require(renderer, "Current weapon SDK renderer is missing");
            var proxies = renderer.skeletonDataAsset.atlasAssets.OfType<NativeAppearanceAtlasAsset>().ToArray();
            Require(proxies.Length > 0 && proxies.All(p => p.LocalSourceAtlas && !string.IsNullOrEmpty(p.SourceGuid)), "Current skeleton did not retain its original atlas proxy/local binding");
            host.SetActive(true); yield return null; yield return null;
            Require(renderer.valid && renderer.Skeleton != null && renderer.Skeleton.Skin.Name == renderer.initialSkinName,
                "Current proxy-backed skeleton or original skin did not initialize");
            var bridge = instance.GetComponentInChildren<NativeSpineAppearanceAdapter>();
            renderer.Update(.35f); bridge.UpdateAnimationAndMesh(); yield return null;
            var mesh = renderer.GetComponent<MeshFilter>().sharedMesh;
            var liteRenderer = instance.GetComponentInChildren<AppearanceRendererLite>();
            var materials = liteRenderer.GetIndependentMaterials();
            Require(mesh && mesh.vertexCount > 0 && mesh.triangles.Length > 0, "Current proxy-backed weapon mesh is empty");
            Require(bindings.OpenTextureHandles > 0 && materials.All(m => m && m.mainTexture && m.mainTexture.width > 32 && m.shader.isSupported),
                "Current proxy-backed high-resolution texture/material request failed");
            Require(proxies.All(p => ReferenceEquals(p.GetAtlas(false), p.LocalSourceAtlas.GetAtlas(false))), "Current native atlas proxy lost its original source");
            var bounds = renderer.GetComponent<MeshRenderer>().bounds;
            var cameraObject = new GameObject("Current offscreen weapon camera"); var camera = cameraObject.AddComponent<Camera>();
            camera.orthographic = true; camera.orthographicSize = Mathf.Max(bounds.size.x, bounds.size.y) * .65f + .05f;
            camera.transform.position = bounds.center - new Vector3(0, 0, 100); camera.farClipPlane = 300;
            camera.backgroundColor = Color.black; camera.clearFlags = CameraClearFlags.SolidColor;
            var render = new RenderTexture(512, 512, 24); render.Create(); camera.targetTexture = render;
            camera.Render(); RenderTexture.active = render;
            var image = new Texture2D(512, 512, TextureFormat.RGBA32, false);
            image.ReadPixels(new Rect(0, 0, 512, 512), 0, 0); image.Apply();
            int visible = image.GetPixels32().Count(p => p.r > 8 || p.g > 8 || p.b > 8);
            Require(visible > 100, "Current proxy-backed weapon image is empty");
            File.WriteAllBytes(Path.Combine(Work, "current-atlas-" + name + ".png"), image.EncodeToPNG());
            RenderTexture.active = null; camera.targetTexture = null; render.Release();
            Object.Destroy(render); Object.Destroy(image); Object.Destroy(cameraObject);
            int vertices = mesh.vertexCount, requests = bindings.OpenTextureHandles;
            Object.Destroy(host); yield return null; yield return null;
            Require(bindings.OpenAssetHandles == 0 && bindings.OpenTextureHandles == 0, "Current weapon texture requests did not release");
            bindings.Dispose(); manager.Dispose(); Object.Destroy(config); cases++;
            File.WriteAllText(Path.Combine(Work, "current-atlas-" + name + "-result.json"),
                "{\"passed\":true,\"vertices\":" + vertices + ",\"textureRequests\":" + requests + ",\"visiblePixels\":" + visible + "}");
            if (error != null) throw new Exception(error);
        }
        File.WriteAllText(Path.Combine(Work, "current-home-weapon-atlas-render-result.json"), "{\"passed\":true,\"cases\":" + cases + "}");
    }
}
