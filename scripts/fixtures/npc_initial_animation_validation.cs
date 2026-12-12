using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class NpcInitialAnimationValidation
{
    const string Key = "Zjcs.NpcInitialAnimations.Active";
    static NpcInitialAnimationValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Original NPC initial-animation validation").AddComponent<NpcInitialAnimationRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Original NPC initial-animation validation timed out."));
        };
    }
    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if (!File.Exists(Path.Combine(work, ".zjcs-validation.json")) || !Path.GetFullPath(Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned isolated NPC animation project required.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error != null) Debug.LogException(error);
        else Debug.Log("NPC_INITIAL_ANIMATION_RUNTIME_PASSED: fixed-source override, shared starting-name routing, actual 10608 native model/animation/meshes, rendered frame, no-override/proxy guards and texture release. Delegate host and Player remain required.");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class NpcInitialAnimationRunner : MonoBehaviour
{
    int errors;
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true;
        Application.logMessageReceived += (_, __, type) => { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };
        var run = Check();
        while (true)
        {
            object current;
            try { if (!run.MoveNext()) break; current = run.Current; }
            catch (Exception error) { NpcInitialAnimationValidation.Finish(error); yield break; }
            yield return current;
        }
        NpcInitialAnimationValidation.Finish(errors == 0 ? null : new Exception("Unexpected NPC animation runtime errors: " + errors));
    }
    IEnumerator Check()
    {
        var initial = OfflinePartnerNpcInitialAnimations.LoadDefault();
        Require(!string.IsNullOrEmpty(initial.Manifest), "Fixed official configuration source");
        Require(initial.TryGetOverride(10608, out string animation) && animation == "200/idle_01", "Actual source override");
        Require(OfflinePartnerDetailConfiguration.GetNpcStartingAnimName(10608) == animation, "Formal shared detail entry uses the source override");
        Require(!initial.TryGetOverride(10609, out string missing) && missing == string.Empty
            && OfflinePartnerDetailConfiguration.GetNpcStartingAnimName(10609) == "npc_10609/idle_01", "Original default name remains available");
        Require(!initial.TryOverride(null, 10608), "Original null-model guard");
        var blank = new GameObject("Missing proxy guard");
        Require(!initial.TryOverride(blank, 10608), "Original missing-proxy guard"); Object.Destroy(blank);
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var camera = new GameObject("Muted native NPC camera", typeof(Camera), typeof(AudioListener)).GetComponent<Camera>();
        camera.transform.position = new Vector3(0, 0, -10); camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.15f, .18f, .2f);
        var target = new RenderTexture(608, 1080, 24); camera.targetTexture = target;
        var canvas = new GameObject("Original NPC figure viewport", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 1;
        var scaler = canvas.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1080, 1920); scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
        var assets = Resources.Load<PartnerNativeDetailActorAssets>("Partners/PartnerNativeDetailActorAssets");
        Require(assets, "Formal shared NPC actor assets");
        var config = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
        using var manager = new AppearanceAssetManager(config, _ => new Release());
        var textures = new OfflinePartnerUiTextureResources(assets, manager);
        var previousTextures = ProfessionAppearanceTextureBindings.Current; ProfessionAppearanceTextureBindings.Current = textures;
        try
        {
            var prefab = assets.LoadPrefab("Appearance/Npc/10608/NpcModel_UI_10608"); Require(prefab, "Original 10608 figure prefab");
            var staging = new GameObject("Inactive NPC figure binding", typeof(RectTransform)); staging.SetActive(false); staging.transform.SetParent(canvas.transform, false);
            var model = Object.Instantiate(prefab, staging.transform, false); model.SetActive(false); textures.BindTree(model);
            model.transform.SetParent(canvas.transform, false); model.transform.localPosition = Vector3.zero; model.transform.localRotation = Quaternion.identity;
            Require(Vector3.Distance(model.transform.localScale, prefab.transform.localScale) < .001f, "Original KeepScale transform");
            model.SetActive(true); Object.Destroy(staging); yield return null; yield return new WaitForSeconds(.15f);
            var proxy = model.GetComponent<SkeletonGraphicProxy>(); Require(proxy && proxy.SkeletonGraphic, "Original graphic proxy");
            var native = proxy.SkeletonGraphic.GetComponent<PartnerNativeUiActor>(); Require(native && native.AnimationState != null, "Formal native actor initialized");
            Require(native.GetOrLoadAnimation(animation) != null, "Original override animation exists in the actual model");
            Require(initial.TryOverride(model, 10608) && native.AnimationState.GetCurrent(0).Animation.Name == animation, "Original override plays on the actual native model");
            Require(!initial.TryOverride(model, 10609) && native.AnimationState.GetCurrent(0).Animation.Name == animation, "Absent override leaves the current track unchanged");
            yield return new WaitForSeconds(.2f); Canvas.ForceUpdateCanvases();
            Require(model.GetComponentsInChildren<CanvasRenderer>().Any(renderer => renderer.GetMesh() && renderer.GetMesh().vertexCount > 0), "Original NPC produces real meshes");
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            var previous = RenderTexture.active; RenderTexture.active = target;
            var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
            pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); pixels.Apply();
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "npc-initial-animation-10608.png"), pixels.EncodeToPNG());
            RenderTexture.active = previous; Object.Destroy(pixels);
            model.SetActive(false); Object.Destroy(model); yield return null; manager.Update();
            Require(textures.LoadedResourceTextureCount == 0, "Original figure releases high-quality textures");
        }
        finally { ProfessionAppearanceTextureBindings.Current = previousTextures; }
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    sealed class Release : IDisposable { public void Dispose() { } }
}
