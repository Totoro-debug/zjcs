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
using Zjcs.Offline.World.NativeMap14EntityLifecycle;
using Zjcs.Offline.World.NativeMapNpcPresentation;
using Zjcs.Official.MapDisplays;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityStoryOperations;
using Zjcs.Official.EntityBubbleTips;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class IslandNpcViewsValidation
{
    const string Key = "Zjcs.IslandNpcViewsValidation";
    static IslandNpcViewsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Current NPC source presentation validation").AddComponent<IslandNpcViewsRunner>();
        };
        EditorApplication.update += () => { if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", float.MaxValue)) Finish(new TimeoutException()); };
    }
    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if (!Path.GetFullPath(Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar)) throw new InvalidOperationException("Owned project required");
        SessionState.SetBool(Key, true); SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error == null) Debug.Log("ISLAND_NATIVE_NPC_ASSETS_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}
public sealed class IslandNpcViewsRunner : MonoBehaviour
{
    Exception loggedError;
    void OnEnable() => Application.logMessageReceived += OnLog;
    void OnDisable() => Application.logMessageReceived -= OnLog;
    void OnLog(string message, string stack, LogType type)
    { if (loggedError == null && (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)) loggedError = new InvalidOperationException(message + "\n" + stack); }
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    IEnumerator Start()
    {
        var stack = new Stack<IEnumerator>(); stack.Push(Check());
        while (stack.Count > 0)
        {
            object next;
            try { if (!stack.Peek().MoveNext()) { stack.Pop(); continue; } next = stack.Peek().Current; }
            catch (Exception error) { IslandNpcViewsValidation.Finish(error); yield break; }
            if (next is IEnumerator nested) { stack.Push(nested); continue; }
            yield return next;
        }
        IslandNpcViewsValidation.Finish(loggedError);
    }
    IEnumerator Check()
    {
        Application.runInBackground = true; AudioListener.volume = 0;
        const string folder = "Assets/Official/World/Map/10/NativeNpcViewsCurrent/";
        var root = Resources.Load<GameObject>("Map10/Native/Npcs/8402-root");
        var view = Resources.Load<GameObject>("Map10/Native/Npcs/8402-view");
        Require(root && view, "Actual source-selected NPC root and view import");
        foreach (var prefab in new[] { root, view })
            Require(prefab.GetComponentsInChildren<Transform>(true).All(t => t.GetComponents<Component>().All(c => c)), "Every original native component has a real script: " + prefab.name);
        var entityBinding = root.GetComponent<NativeMyEntityBinding>();
        Require(entityBinding && entityBinding.Owner == root.GetComponent<Zjcs.Official.EntityLifecycle.MyEntity>(), "The native root has one shared entity lifecycle adapter");
        Require(new SerializedObject(root.GetComponent<MyMapDisplay>()).FindProperty("mMyEntity").objectReferenceValue == entityBinding,
            "The original map-display owner points to its shared lifecycle adapter");
        Require(entityBinding is Zjcs.Official.World.Map13EntityVisibilityViews.IMap13EntityVisibilityBinding,
            "The same lifecycle adapter exposes original client visibility");
        var nativeAssets = new NativeMapNpcResources("Map10/Native/Npcs/registry");
        string originalRoot = "Assets/Prefabs/EcEntity/MapWorld/WorldNPC/CommonNPC/8402.prefab";
        using (var handle = nativeAssets.LoadAssetAsync<GameObject>(originalRoot))
        {
            bool completed = false; handle.Completed += item => completed = item.Result == root;
            Require(completed && handle.Status == 2 && handle.Result == root && nativeAssets.OpenHandles == 1, "The original asynchronous entity-loader boundary resolves the exact authored root address");
        }
        var selector = nativeAssets.Selector.Get(8402, 10, 10, null, Zjcs.Official.World.Map13Entities.GroundType.None, "");
        Require(selector != null, "Current original display-selector fallback");
        using (var handle = nativeAssets.LoadPrefab(selector.DisplayPath))
            Require(handle.IsValid && handle.Status == 2 && handle.Result == view && nativeAssets.OpenHandles == 1, "Original display pool loader resolves the source-selected view");
        Require(nativeAssets.OpenHandles == 0, "Original loader leases release independently");
        var driver = view.GetComponent<ECViewDriver>(); Require(driver, "Original EC view driver");
        var serialized = new SerializedObject(driver); var references = serialized.FindProperty("mECViews");
        Require(references.isArray && references.arraySize > 0, "Original managed view list survives import");
        for (int index = 0; index < references.arraySize; index++)
            Require(references.GetArrayElementAtIndex(index).managedReferenceValue != null, "Every original top-level view deserializes");
        Require(view.GetComponentInChildren<Zjcs.Official.EntityBubbleTips.BubbleTipUI>(true), "Original NPC bubble component");
        var catalog = AssetDatabase.LoadAssetAtPath<NativeSpineAppearanceCatalog>(folder + "IslandNpcAppearanceCatalog.asset");
        Require(catalog && catalog.Config && catalog.Textures.Length > 0, "Original appearance configuration and resolution textures");
        var config = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
        using var manager = new AppearanceAssetManager(config, _ => new Lease());
        using var bindings = new NativeSpineAppearanceBindings(catalog, manager);
        var stage = new GameObject("Inactive source model presentation"); stage.SetActive(false);
        // Exercise the complete authored model subtree. Entity driver/container
        // lifecycle is validated separately when the formal NPC host is connected.
        var model = Object.Instantiate(view.transform.Find("Model").gameObject, stage.transform, false);
        foreach (var lite in model.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(bindings);
        var renderer = model.GetComponentInChildren<SkeletonMecanim>(true);
        var bridge = model.GetComponentInChildren<NativeSpineAppearanceAdapter>(true);
        var lazy = model.GetComponentInChildren<SpineLazyAnimLoad>(true);
        Require(renderer && bridge && lazy && lazy.SplitBinarySo, "Actual skeleton, application bridge and split metadata");
        var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        Require(pipeline, "Shared original render pipeline"); GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("Validation light").AddComponent<Light2D>(); light.lightType = Light2D.LightType.Global; light.intensity = 1;
        var camera = new GameObject("Original NPC model render").AddComponent<Camera>(); camera.orthographic = true;
        camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.black;
        camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        stage.SetActive(true); yield return null; yield return null;
        Require(renderer.valid && renderer.Skeleton.Data.Animations.Count >= 945 && bridge.Source == renderer, "Complete shared formal NPC timelines initialize");
        var translator = renderer.Translator; Require(translator.GetAnimationDelegate != null, "Original lazy animation callback");
        var animator = renderer.GetComponent<Animator>();
        foreach (string state in new[] { "Idle_01", "appear_01", "disappear_01" })
        {
            Require(animator.HasState(0, Animator.StringToHash(state)), "Actual original animator state: " + state);
            animator.Play(state, 0, .35f); animator.Update(0); renderer.Update(.02f); renderer.LateUpdate(); bridge.UpdateAnimationAndMesh();
            yield return null;
            var mesh = renderer.GetComponent<MeshFilter>().sharedMesh;
            Require(mesh && mesh.vertexCount > 0 && mesh.triangles.Length > 0, "Source animation renders actual geometry: " + state);
            var bounds = renderer.GetComponent<MeshRenderer>().bounds;
            camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, bounds.center.z - 10);
            camera.orthographicSize = Mathf.Max(bounds.size.x, bounds.size.y) * .7f;
            var target = new RenderTexture(384, 384, 24); target.Create(); camera.targetTexture = target; camera.Render();
            var previous = RenderTexture.active; RenderTexture.active = target;
            var image = new Texture2D(384, 384, TextureFormat.RGB24, false); image.ReadPixels(new Rect(0, 0, 384, 384), 0, 0); image.Apply(); RenderTexture.active = previous;
            Require(image.GetPixels32().Count(p => p.r > 10 || p.g > 10 || p.b > 10) > 500, "Actual source NPC pixels: " + state);
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "island-npc-view-" + state + ".png"), image.EncodeToPNG());
            Object.Destroy(image); camera.targetTexture = null; target.Release(); Object.Destroy(target);
        }
        Require(bindings.OpenTextureHandles > 0, "Original appearance loader owns source texture handles");
        yield return Bubble(view);
        Object.Destroy(stage); yield return null; yield return null;
        Require(translator.GetAnimationDelegate == null && bindings.OpenTextureHandles == 0 && bindings.OpenAssetHandles == 0, "Original model destruction releases appearance and animation bindings");
        Object.Destroy(config);
        Debug.Log("Verified complete source root/view imports and native managed references, actual model subtree skin/material/animation rendering and resource cleanup; formal NPC host integration remains required.");
    }
    IEnumerator Bubble(GameObject view)
    {
        var parent = new GameObject("Native bubble lifecycle boundary"); parent.SetActive(false);
        parent.AddComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
        var instance = Object.Instantiate(view.GetComponentInChildren<BubbleTipUI>(true).gameObject, parent.transform, false);
        var bubble = instance.GetComponent<BubbleTipUI>(); var service = new Dialogues(); bubble.Services = service;
        var font = Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic");
        Require(font && font.sourceFontFile, "The host supplies the actual shared original language font");
        foreach (var text in instance.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldMultiLanguageText>(true))
        { text.Localizer = key => key; text.FontProvider = () => font; }
        typeof(BubbleTipUI).GetField("mShowInterval", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(bubble, .02f);
        typeof(BubbleTipUI).GetField("mWordInterval", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(bubble, .005f);
        instance.SetActive(true); parent.SetActive(true); yield return null;
        Canvas.ForceUpdateCanvases();
        int completions = 0;
        var dialogField = typeof(BubbleTipUI).GetField("mDialogId", BindingFlags.Instance | BindingFlags.NonPublic);
        bubble.Init(1, .01f, 1, true, () => completions++);
        float start = Time.time;
        while ((int)dialogField.GetValue(bubble) != 0 && Time.time - start < 3) yield return null;
        Require(completions == 0 && service.Queries == 1 && service.Texts == 2 && (int)dialogField.GetValue(bubble) == 0, "Original instant bubble queue and finish clear the stored callback before its invocation");
        var canvas = (CanvasGroup)typeof(BubbleTipUI).GetField("ContentCG", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(bubble);
        Require(canvas.alpha == 0, "Original bubble finish hides its canvas");
        bubble.Init(1, .01f, 1, false, () => completions++);
        start = Time.time; while ((int)dialogField.GetValue(bubble) != 0 && Time.time - start < 3) yield return null;
        Require(completions == 0 && service.Texts == 4 && (int)dialogField.GetValue(bubble) == 0 && canvas.alpha == 0, "Original shared typewriter completion advances and finishes the bubble");
        bubble.Init(1, .01f, -1, true, () => completions++);
        int initial = service.Queries; start = Time.time;
        while (service.Queries == initial && Time.time - start < 3) yield return null;
        Require(service.Queries > initial && completions == 0, "Original negative repeat count restarts without completion");
        bubble.StopBubble(); int queries = service.Queries; yield return new WaitForSeconds(.15f);
        Require(service.Queries == queries && canvas.alpha == 0, "Original explicit stop cancels the owned coroutine and hides content");
        instance.SetActive(false); instance.SetActive(true); yield return null;
        Require(service.Queries == queries, "Stopped bubble does not restart on enable");
        Object.Destroy(parent); yield return null;
    }
    sealed class Dialogues : IBubbleTipUIService
    {
        public int Queries, Texts;
        public List<BubbleDialogInfo> GetDialogInfosById(int id)
        { Queries++; return new List<BubbleDialogInfo> { new BubbleDialogInfo { Id = id, Order = 0 }, new BubbleDialogInfo { Id = id, Order = 1 } }; }
        public string GetText(string key) { Texts++; Require(key.StartsWith("bubble_dialog_1_"), "Original bubble language-key format"); return "Test"; }
    }
    sealed class Lease : IDisposable { public void Dispose() { } }
}
