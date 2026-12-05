using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentExistingUiSkeletonValidation
{
    const string Key = "CurrentExistingUiSkeletonValidation.Active";
    public static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    static CurrentExistingUiSkeletonValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Existing UI skeleton checks").AddComponent<CurrentExistingUiSkeletonRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Changed UI skeleton validation timed out"), new JArray());
        };
    }
    public static void Run()
    {
        Require(File.Exists(Path.Combine(Work, ".zjcs-validation.json")), "Owned validation directory");
        Require(Application.isBatchMode, "Quiet batch validation required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 900);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error, JArray observations)
    {
        SessionState.SetBool(Key, false);
        var input = JObject.Parse(File.ReadAllText(Path.Combine(Work, "ui-skeleton-validation-cases.json")));
        File.WriteAllText(Path.Combine(Work, "ui-skeleton-unity-result.json"), new JObject {
            ["passed"] = error == null, ["error"] = error?.ToString(), ["plan_sha256"] = input["plan_sha256"],
            ["observations"] = observations
        }.ToString());
        if (error != null) Debug.LogException(error);
        else Debug.Log("[Current existing UI skeletons] passed: " + observations.Count);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
    public static void Require(bool condition, string message)
    { if (!condition) throw new InvalidDataException(message); }
}

public sealed class CurrentExistingUiSkeletonRunner : MonoBehaviour
{
    readonly JArray observations = new JArray();
    int errors;
    Camera cameraUi;
    RenderTexture target;
    Canvas canvas;
    IEnumerator Start()
    {
        Application.logMessageReceived += (_, __, type) => { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };
        var run = Check();
        while (true)
        {
            object current;
            try { if (!run.MoveNext()) break; current = run.Current; }
            catch (Exception error) { CurrentExistingUiSkeletonValidation.Finish(error, observations); yield break; }
            yield return current;
        }
        CurrentExistingUiSkeletonValidation.Finish(errors == 0 ? null : new Exception("Unexpected render errors: " + errors), observations);
    }
    IEnumerator Check()
    {
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        cameraUi = new GameObject("UI skeleton capture camera", typeof(Camera)).GetComponent<Camera>();
        cameraUi.clearFlags = CameraClearFlags.SolidColor; cameraUi.backgroundColor = new Color(.15f, .18f, .2f);
        cameraUi.transform.position = new Vector3(0, 0, -10);
        target = new RenderTexture(450, 800, 24); cameraUi.targetTexture = target;
        canvas = new GameObject("UI skeleton capture canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = cameraUi; canvas.planeDistance = 1;
        var scaler = canvas.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1080, 1920); scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
        var input = JObject.Parse(File.ReadAllText(Path.Combine(CurrentExistingUiSkeletonValidation.Work, "ui-skeleton-validation-cases.json")));
        foreach (var row in input["rows"])
        {
            string wrapperPath = (string)row["wrapper"];
            var asset = AssetDatabase.LoadAssetAtPath<PartnerNativeUiSkeletonAsset>(wrapperPath);
            Require(asset, "Actual installed wrapper imported: " + wrapperPath);
            var payload = (TextAsset)typeof(PartnerNativeUiSkeletonAsset).GetField("payload", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(asset);
            Require(Sha(payload.bytes) == (string)row["sha256"], "Actual imported staged current payload");
            var catalog = Resources.Load<PartnerNativeDetailActorAssets>((string)row["catalog"]);
            Require(catalog, "Original appearance catalog");
            var managerConfig = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
            using var manager = new AppearanceAssetManager(managerConfig, _ => new Subscription());
            var npcCatalog = Resources.Load<PartnerNativeDetailActorAssets>("CurrentExistingUiSkeletonValidation/NpcAssets");
            Require(npcCatalog, "Existing shared NPC texture catalog projection");
            var npcTextures = new OfflinePartnerUiTextureResources(npcCatalog, manager);
            var textures = new OfflinePartnerUiTextureResources(catalog, manager, npcTextures);
            YooAssetTextureLoader npcLoader = null;
            if ((int)row["npc_id"] == 8402)
            {
                npcLoader = Object.Instantiate(AssetDatabase.LoadAssetAtPath<YooAssetTextureLoader>((string)row["npc_loader"]));
                Require(npcLoader, "Installed shared original NPC High loader");
                var pages = new SerializedObject(asset).FindProperty("pages");
                var aliases = new Dictionary<string, Texture>();
                for (int i = 0; i < pages.arraySize; i++)
                {
                    var page = pages.GetArrayElementAtIndex(i);
                    var texture = (Texture)page.FindPropertyRelative("Placeholder").objectReferenceValue;
                    aliases.Add(texture.name, texture);
                }
                npcLoader.placeholderMap = npcLoader.placeholderMap.ToArray();
                for (int i = 0; i < npcLoader.placeholderMap.Length; i++)
                {
                    var mapping = npcLoader.placeholderMap[i];
                    if (!aliases.TryGetValue(mapping.placeholderTexture.name, out var local)) continue;
                    var original = (Texture2D)mapping.placeholderTexture;
                    var isolated = (Texture2D)local;
                    Require(original.width == isolated.width && original.height == isolated.height
                        && original.format == isolated.format && original.GetRawTextureData().SequenceEqual(isolated.GetRawTextureData()),
                        "Isolated placeholder alias retains the actual original image: " + local.name);
                    mapping.placeholderTexture = local; npcLoader.placeholderMap[i] = mapping;
                }
            }
            var bindings = new ScopedBindings(textures, npcLoader);
            var previousTextures = ProfessionAppearanceTextureBindings.Current;
            ProfessionAppearanceTextureBindings.Current = textures;
            try
            {
                int selected = 0;
                foreach (string prefabPath in row["prefabs"].Values<string>())
                {
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
                    Require(prefab, "Original existing prefab");
                    var original = prefab.GetComponentsInChildren<PartnerNativeUiActor>(true).First(actor => actor.SkeletonDataAsset == asset);
                    // The NPC graphics are original descendants of the team icon;
                    // clone that graphic tree without running unrelated page services.
                    var source = (int)row["npc_id"] == 0 ? prefab : original.gameObject;
                    var slot = new GameObject("Inactive native actor", typeof(RectTransform));
                    slot.SetActive(false); slot.transform.SetParent(canvas.transform, false);
                    var model = Object.Instantiate(source, slot.transform, false); model.SetActive(false);
                    model.transform.SetParent(canvas.transform, false); Destroy(slot);
                    textures.BindTree(model);
                    foreach (var appearance in model.GetComponentsInChildren<AppearanceUILite>(true)) appearance.Configure(bindings);
                    model.SetActive(true);
                    yield return null;
                    var actor = model.GetComponentsInChildren<PartnerNativeUiActor>(true).Single(value => value.SkeletonDataAsset == asset);
                    Require(actor.Pose != null && actor.Graphic.State != null, "Original native actor initialized");
                    var skeleton = actor.Graphic.State;
                    if ((int)row["npc_id"] == 8402)
                    {
                        var skin = skeleton.CreateSkin("Existing NPC 8402 validation selection");
                        foreach (string name in new[] { "body_8402", "pWeapon_200_G_8402" })
                        {
                            var part = asset.Data.SkinCatalog.FindSkin(name);
                            Require(part != null, "Existing native NPC skin " + name); skin.AddSkin(part);
                        }
                        skeleton.SetSkin(skin); skeleton.SetToSetupPose(); skeleton.UpdateCache();
                    }
                    int sampled = 0;
                    foreach (string name in asset.Data.AnimationNames)
                    {
                        var clip = actor.Pose.GetOrLoadAnimation(name);
                        Require(clip != null && float.IsFinite(clip.Duration), "Parse every selected animation: " + name);
                        actor.Pose.ClearTrack(0); skeleton.SetToSetupPose(); skeleton.UpdateCache();
                        actor.Pose.Play(skeleton, name, false);
                        foreach (float delta in new[] { 0f, Math.Max(1f / 60, clip.Duration / 2), Math.Max(1f / 60, clip.Duration / 2) })
                        {
                            actor.Pose.Apply(skeleton, delta);
                            for (int bone = 0; bone < asset.Data.BoneCount; bone++)
                            {
                                if (!skeleton.Pose.IsActive(bone)) continue;
                                var world = skeleton.Pose.World(bone);
                                Require(float.IsFinite(world.m00) && float.IsFinite(world.m01) && float.IsFinite(world.m03)
                                    && float.IsFinite(world.m10) && float.IsFinite(world.m11) && float.IsFinite(world.m13), "Finite sampled constraints");
                            }
                        }
                        sampled++;
                    }
                    string idle = (int)row["npc_id"] == 8402 ? "npc_8402/idle_01" : actor.StartingAnimation;
                    actor.Pose.ClearTrack(0); skeleton.SetToSetupPose(); skeleton.UpdateCache();
                    actor.Pose.Play(skeleton, idle, true); actor.Pose.Apply(skeleton, .15f);
                    actor.Graphic.ApplyAnimation();
                    foreach (var appearance in model.GetComponentsInChildren<AppearanceUILite>(true))
                    {
                        appearance.MarkUnloadTextureImmediately(); appearance.enabled = false; appearance.enabled = true;
                    }
                    Canvas.ForceUpdateCanvases();
                    var vertices = model.GetComponentsInChildren<CanvasRenderer>(true)
                        .SelectMany(renderer => { var mesh = renderer.GetMesh(); return mesh ? mesh.vertices.Select(point => model.transform.InverseTransformPoint(renderer.transform.TransformPoint(point))) : Enumerable.Empty<Vector3>(); }).ToArray();
                    Require(vertices.Length > 0 && vertices.All(v => float.IsFinite(v.x) && float.IsFinite(v.y)), "Actual original graphic generates finite geometry");
                    var bounds = new Bounds(vertices[0], Vector3.zero); foreach (var point in vertices) bounds.Encapsulate(point);
                    var rect = (RectTransform)model.transform; rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f);
                    float fit = Math.Min(650f / Math.Max(1, bounds.size.x), 1400f / Math.Max(1, bounds.size.y));
                    rect.localScale = Vector3.one * fit; rect.anchoredPosition = -(Vector2)bounds.center * fit;
                    yield return null;
                    string screenshot = "ui-skeleton-" + observations.Count + ".png";
                    Capture(screenshot);
                    observations.Add(new JObject { ["wrapper"] = wrapperPath, ["prefab"] = prefabPath, ["sha256"] = Sha(payload.bytes),
                        ["animations_sampled"] = sampled, ["bones"] = asset.Data.BoneCount, ["vertices"] = vertices.Length, ["screenshot"] = screenshot });
                    model.SetActive(false); Destroy(model); yield return null; manager.Update();
                    Require(textures.LoadedResourceTextureCount == 0 && npcTextures.LoadedResourceTextureCount == 0,
                        "Original High textures released"); selected++;
                }
                Require(selected == row["prefabs"].Count(), "All existing model selections exercised");
            }
            finally { ProfessionAppearanceTextureBindings.Current = previousTextures; if (npcLoader) Destroy(npcLoader); }
        }
        Require(observations.Count == 6, "Both pages, both weapon parts and both NPC packets");
    }
    void Capture(string name)
    {
        Canvas.ForceUpdateCanvases();
        RenderPipeline.SubmitRenderRequest(cameraUi, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var previous = RenderTexture.active; RenderTexture.active = target;
        var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); pixels.Apply();
        File.WriteAllBytes(Path.Combine(CurrentExistingUiSkeletonValidation.Work, name), pixels.EncodeToPNG());
        RenderTexture.active = previous; Destroy(pixels);
    }
    static string Sha(byte[] bytes)
    { using var digest = SHA256.Create(); return BitConverter.ToString(digest.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant(); }
    static void Require(bool value, string message) => CurrentExistingUiSkeletonValidation.Require(value, message);
    sealed class Subscription : IDisposable { public void Dispose() { } }
    sealed class ScopedBindings : IProfessionAppearanceUILiteBindings
    {
        readonly OfflinePartnerUiTextureResources resources;
        readonly YooAssetTextureLoader npcLoader;
        public ScopedBindings(OfflinePartnerUiTextureResources resources, YooAssetTextureLoader npcLoader)
        { this.resources = resources; this.npcLoader = npcLoader; }
        public AppearanceConfig Config => resources.Config;
        public IProfessionAppearanceUIAssetManager AssetManager => resources.AssetManager;
        public IProfessionAppearanceCharacterAsset LoadAsset(string path) => npcLoader &&
            path == "Assets/AppearanceAssets/Npc/npc_middle_model/npc_middle_model_TextureLoader_High.asset"
                ? new AssetHandle(npcLoader) : resources.LoadAsset(path);
    }
    sealed class AssetHandle : IProfessionAppearanceCharacterAsset
    {
        public ScriptableObject Result { get; private set; }
        public AssetHandle(ScriptableObject asset) { Result = asset; }
        public void Dispose() { Result = null; }
    }
}
