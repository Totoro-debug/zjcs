using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.NativeResourcePacks;
using Object = UnityEngine.Object;

namespace Zjcs.Editor.NativeResourcePacks
{
    public static class NativeResourcePackValidation
    {
        private const string Address = "__NativeResourcePackValidation";
        private const string Prefab = "Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/GameObject/playable_damage_zhendong_only.prefab";
        private const string Text = "Assets/Game/Resources/Home/income-item-details.json";
        private const string SpriteAsset = "Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/Sprite/Fx_DaoGuang_151_F.asset";
        private const string SharedAnimation = "Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/Effect/Animation/Eff_Monster3357_Skill02_1";
        private const string SharedAnimationAddress = "Combat/SkillGraphs/Effect/Animation/Eff_Monster3357_Skill02_1";
        [Serializable] private sealed class Result { public bool passed; public string error; public List<string> checks = new List<string>(); }
        private sealed class PriorProvider : ResourcesAPI
        {
            public int reads, allReads, asyncReads;
            protected override Object Load(string path, Type type) { reads++; return base.Load(path, type); }
            protected override Object[] LoadAll(string path, Type type) { allReads++; return base.LoadAll(path, type); }
            protected override ResourceRequest LoadAsync(string path, Type type) { asyncReads++; return base.LoadAsync(path, type); }
        }
        private static readonly Result result = new Result();
        private static NativeResourcePackScope scope;
        private static ResourcesAPI previous;
        private static string directory, indexPath;
        private static ResourceRequest request;
        private static double deadline;
        private static GameObject loaded;
        private static PriorProvider priorProvider;
        private static bool checkingFallback;

        public static void Run()
        {
            try {
                string workspace = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
                if (string.IsNullOrEmpty(workspace) || !File.Exists(Path.Combine(workspace, ".zjcs-validation.json")))
                    throw new InvalidOperationException("Use an owned validation workspace.");
                directory = Path.Combine(workspace, "native-pack-validation-" + Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(directory);
                previous = ResourcesAPI.overrideAPI;
                var ambiguous = NativeResourcePackBuild.AmbiguousResourceRoots(new[] { SharedAnimation + ".anim", SharedAnimation + ".controller", Prefab });
                Check(ambiguous.Length == 2 && ambiguous.Contains(SharedAnimation + ".anim") && ambiguous.Contains(SharedAnimation + ".controller"),
                    "same-name official animation and controller are both retained as built-in dependency roots");
                var originalClip = Resources.Load<AnimationClip>(SharedAnimationAddress);
                var originalController = Resources.Load<RuntimeAnimatorController>(SharedAnimationAddress);
                Check(originalClip && originalController, "original typed Resources lookups resolve both assets at the same address");
                Check(!Resources.Load(Address + "/Prefab"), "validation addresses have no built-in counterpart");
                var original = AssetDatabase.LoadAssetAtPath<GameObject>(Prefab);
                Check(original && original.GetComponentsInChildren<Component>(true).All(component => component), "official prefab has no missing component bindings");
                var bundle = BuildPipeline.BuildAssetBundles(directory, new[] { new AssetBundleBuild {
                    assetBundleName = "native-validation", assetNames = new[] { Prefab, Text, SpriteAsset } } },
                    BuildAssetBundleOptions.ChunkBasedCompression, BuildTarget.StandaloneWindows64);
                Check(bundle && bundle.GetAllDependencies("native-validation").Length == 0, "native Windows pack builds without external bundle dependencies");
                string bundlePath = Path.Combine(directory, "native-validation");
                var manifest = new NativeResourcePackManifest { format = 1, unityVersion = Application.unityVersion,
                    bundles = new[] { new NativeResourceBundle { name = "fixture", file = "native-validation", bytes = new FileInfo(bundlePath).Length,
                        sha256 = NativeResourcePackScope.DigestFile(bundlePath) } },
                    resources = new[] { new NativeResourceEntry { resource = Address + "/Prefab", bundle = "fixture", asset = Prefab.ToLowerInvariant() },
                        new NativeResourceEntry { resource = Address + "/Text", bundle = "fixture", asset = Text.ToLowerInvariant() },
                        new NativeResourceEntry { resource = Address + "/Sprite", bundle = "fixture", asset = SpriteAsset.ToLowerInvariant() } } };
                indexPath = Path.Combine(directory, "index.json");
                File.WriteAllText(indexPath, JsonUtility.ToJson(manifest));
                Reject(() => { using var invalid = new NativeResourcePackScope(indexPath, new string('0', 64)); }, "changed index is rejected before installation");
                Check(ResourcesAPI.overrideAPI == previous, "invalid index preserves the previous provider");
                var prior = new PriorProvider();
                priorProvider = prior;
                ResourcesAPI.overrideAPI = prior;
                scope = new NativeResourcePackScope(indexPath, NativeResourcePackScope.DigestFile(indexPath));
                Check(Resources.Load<AnimationClip>(SharedAnimationAddress) == originalClip
                    && Resources.Load<RuntimeAnimatorController>(SharedAnimationAddress) == originalController,
                    "native pack fallback preserves both original typed lookups at an ambiguous address");
                loaded = Resources.Load<GameObject>(Address + "/Prefab");
                Check(loaded && Signature(loaded) == Signature(original), "native prefab names, transforms, component types and hierarchy survive packing");
                Check(Resources.Load<GameObject>((Address + "/Prefab").ToUpperInvariant()) == loaded, "native resource addresses retain case-insensitive lookup");
                Check(Resources.Load<TextAsset>(Address + "/Text").text == AssetDatabase.LoadAssetAtPath<TextAsset>(Text).text, "official resource text is unchanged");
                Check(!Resources.Load<Material>(Address + "/Prefab"), "a typed lookup cannot return an incompatible asset");
                Check(Resources.LoadAll<GameObject>(Address).Single() == loaded, "directory loading returns the packed prefab once");
                Check(Resources.LoadAll<TextAsset>(Address).Length == 1, "directory loading filters native asset types");
                var sprite = Resources.Load<Sprite>(Address + "/Sprite");
                var originalSprite = AssetDatabase.LoadAssetAtPath<Sprite>(SpriteAsset);
                Check(sprite && sprite.rect == originalSprite.rect && sprite.pivot == originalSprite.pivot
                    && sprite.vertices.SequenceEqual(originalSprite.vertices) && sprite.uv.SequenceEqual(originalSprite.uv)
                    && sprite.texture.width == originalSprite.texture.width && sprite.texture.height == originalSprite.texture.height,
                    "native sprite geometry, UVs, pivot and bound texture dimensions survive packing");
                Check(Resources.LoadAll<Sprite>(Address).Single() == sprite, "native sprite directory loading retains type and identity");
                Check(Resources.LoadAll<GameObject>(Address + "NoMatch").Length == 0, "directory prefix matches complete path segments");
                int before = prior.reads;
                Check(Resources.Load<TextAsset>("Home/income-item-details") && prior.reads > before, "built-in fallback calls the previous provider");
                Check(prior.allReads > 0, "directory fallback calls the previous provider");
                request = Resources.LoadAsync<GameObject>(Address + "/Prefab");
                deadline = EditorApplication.timeSinceStartup + 60;
                EditorApplication.update += PollAsync;
            }
            catch (Exception exception) { Finish(exception); }
        }

        private static string Signature(GameObject prefab)
        {
            return string.Join("\n", prefab.GetComponentsInChildren<Transform>(true).Select(transform => {
                string path = transform.name;
                for (var parent = transform.parent; parent; parent = parent.parent) path = parent.name + "/" + path;
                return path + "|" + transform.localPosition.ToString("R") + "|" + transform.localRotation.ToString("R")
                    + "|" + transform.localScale.ToString("R") + "|" + string.Join(",", transform.GetComponents<Component>().Select(component => component ? component.GetType().FullName : "missing"));
            }));
        }

        private static void PollAsync()
        {
            try {
                if (!request.isDone) {
                    if (EditorApplication.timeSinceStartup > deadline) throw new TimeoutException("Native resource async request did not finish.");
                    return;
                }
                if (!checkingFallback) {
                    Check(request.asset == loaded, "completed ResourceRequest returns the same native prefab");
                    request = Resources.LoadAsync<TextAsset>("Home/income-item-details");
                    checkingFallback = true; deadline = EditorApplication.timeSinceStartup + 60; return;
                }
                Check(request.asset is TextAsset && priorProvider.asyncReads > 0, "asynchronous built-in fallback calls the previous provider");
                var prior = ResourcesAPI.overrideAPI;
                scope.Dispose(); scope = null;
                Check(ResourcesAPI.overrideAPI is PriorProvider && ResourcesAPI.overrideAPI != prior, "disposing the pack restores the previous provider");
                Check(loaded && loaded.GetComponent<Transform>(), "disposing the pack preserves already loaded assets");
                string bundlePath = Path.Combine(directory, "native-validation");
                string renamed = bundlePath + ".missing";
                File.Move(bundlePath, renamed);
                try {
                    scope = new NativeResourcePackScope(indexPath);
                    Reject(() => Resources.Load<GameObject>(Address + "/Prefab"), "missing native bundle cannot silently fall back");
                    scope.Dispose(); scope = null;
                }
                finally { File.Move(renamed, bundlePath); }
                string originalIndex = File.ReadAllText(indexPath);
                var manifest = JsonUtility.FromJson<NativeResourcePackManifest>(originalIndex);
                manifest.bundles[0].sha256 = new string('0', 64);
                File.WriteAllText(indexPath, JsonUtility.ToJson(manifest));
                scope = new NativeResourcePackScope(indexPath);
                Reject(() => Resources.Load<GameObject>(Address + "/Prefab"), "changed native bundle is rejected before loading");
                scope.Dispose(); scope = null;
                File.WriteAllText(indexPath, originalIndex);
                NativeResourceStageValidation.Run(indexPath, description => Check(true, description));
                result.passed = true; Finish(null);
            }
            catch (Exception exception) { Finish(exception); }
        }

        private static void Check(bool condition, string description)
        {
            if (!condition) throw new InvalidOperationException(description);
            result.checks.Add(description); Debug.Log("[Native resource validation] " + description);
        }
        private static void Reject(Action action, string description)
        {
            try { action(); }
            catch (InvalidDataException) { Check(true, description); return; }
            throw new InvalidOperationException(description);
        }
        private static void Finish(Exception exception)
        {
            EditorApplication.update -= PollAsync;
            scope?.Dispose(); scope = null;
            ResourcesAPI.overrideAPI = previous;
            if (exception != null) { result.passed = false; result.error = exception.ToString(); Debug.LogException(exception); }
            if (directory != null) File.WriteAllText(Path.Combine(directory, "result.json"), JsonUtility.ToJson(result, true));
            EditorApplication.Exit(result.passed ? 0 : 1);
        }
    }
}
