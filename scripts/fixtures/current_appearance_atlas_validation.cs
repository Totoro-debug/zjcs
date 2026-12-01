using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Spine.Unity;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.AppearanceAtlasAssets;
using Zjcs.Official.HomeHudUI;
using Zjcs.Offline.NativeSpine;
using Object = UnityEngine.Object;

public static class CurrentAppearanceAtlasValidation
{
    static readonly List<Object> owned = new List<Object>();
    static int checks;
    static T Own<T>(T value) where T : Object { owned.Add(value); return value; }
    static void Check(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    sealed class Handle<T> : IHomeHudAssetHandle<T> where T : Object
    {
        T value;
        public Handle(T value) { this.value = value; }
        public bool IsValid => value;
        public int Status => IsValid ? 2 : 0;
        public T Result => value;
        public T WaitForAsyncComplete() => value;
        public event Action<IHomeHudAssetHandle<T>> Completed { add { value?.Invoke(this); } remove { } }
        public void Dispose() { value = null; }
    }
    sealed class Loader : IHomeHudResourceLoader
    {
        public SpineAtlasAsset Asset;
        public int Calls;
        public IHomeHudAssetHandle<T> LoadAssetByGuid<T>(string guid) where T : Object
        { Check(guid == "atlas", "Original source GUID changed"); Calls++; return new Handle<T>(Asset as T); }
        public IHomeHudAssetHandle<T> LoadAssetAsyncByGuid<T>(string guid) where T : Object => LoadAssetByGuid<T>(guid);
    }
    static SpineAtlasAsset Source(int count)
    {
        var texture = Own(new Texture2D(2, 2)); texture.name = "page";
        var material = Own(new Material(Shader.Find("Sprites/Default"))); material.mainTexture = texture;
        var text = Own(new TextAsset("page.png\nsize: 2,2\nformat: RGBA8888\nfilter: Linear,Linear\nrepeat: none\nregion\nbounds: 0,0,2,2\n"));
        return Own(SpineAtlasAsset.CreateRuntimeInstance(text, Enumerable.Repeat(material, count).ToArray(), false));
    }
    static void Guid(AppearanceAtlasAsset proxy)
    {
        JsonUtility.FromJsonOverwrite("{\"mSourceAtlasAsset\":{\"mAssetGuid\":\"atlas\"}}", proxy);
        Check(proxy.SourceGuid == "atlas", "Original nested proxy fields did not deserialize");
    }
    public static void Run()
    {
        var previous = HomeHudResourceScope.ActiveSceneLoader;
        try
        {
            checks = 0;
            var first = Source(1); var second = Source(2);
            var loader = new Loader { Asset = first };
            var proxy = Own(ScriptableObject.CreateInstance<AppearanceAtlasAsset>()); Guid(proxy); proxy.BindResourceLoader(loader);
            proxy.Clear(); Check(loader.Calls == 0, "Clear before first access must not load the original source");
            Check(proxy.PrimaryMaterial == first.PrimaryMaterial && loader.Calls == 1, "PrimaryMaterial did not load/delegate once");
            Check(proxy.Materials.SequenceEqual(first.Materials) && proxy.MaterialCount == first.MaterialCount, "Material delegation changed");
            Check(proxy.IsLoaded == first.IsLoaded && loader.Calls == 1, "IsLoaded must use the cached original source");
            var atlas = proxy.GetAtlas(true);
            Check(ReferenceEquals(atlas, first.GetAtlas(true)) && atlas.Regions.Count == 1, "Metadata-only atlas delegation changed");
            proxy.Clear(); Check(!first.IsLoaded && loader.Calls == 1, "Clear did not clear the loaded source without reloading");
            Check(ReferenceEquals(proxy.GetAtlas(false), first.GetAtlas(false)), "Full atlas delegation changed");
            loader.Asset = second;
            Check(proxy.MaterialCount == 1 && loader.Calls == 1, "The original lazy source cache was not retained");
            Object.DestroyImmediate(first);
            Check(proxy.MaterialCount == 2 && loader.Calls == 2, "A destroyed original source did not reload through its proxy");

            var scoped = Own(ScriptableObject.CreateInstance<AppearanceAtlasAsset>()); Guid(scoped);
            var bound = new Loader { Asset = Source(1) }; scoped.BindResourceLoader(bound);
            var scene = new Loader { Asset = second };
            var host = Own(new GameObject("AtlasOriginalContainer", typeof(HomeHudResourceScope)));
            host.GetComponent<HomeHudResourceScope>().Loader = scene;
            var serialized = new SerializedObject(scoped);
            serialized.FindProperty("mSourceAtlasAsset.ContainerSource").objectReferenceValue = host;
            serialized.ApplyModifiedPropertiesWithoutUndo();
            Check(scoped.MaterialCount == 2 && scene.Calls == 1 && bound.Calls == 0, "Explicit original container priority changed");

            HomeHudResourceScope.ActiveSceneLoader = scene;
            var local = Own(ScriptableObject.CreateInstance<NativeAppearanceAtlasAsset>()); Guid(local);
            var localSource = Source(1);
            serialized = new SerializedObject(local);
            serialized.FindProperty("mLocalSourceAtlas").objectReferenceValue = localSource;
            serialized.ApplyModifiedPropertiesWithoutUndo();
            int previousCalls = scene.Calls;
            Check(local.PrimaryMaterial == localSource.PrimaryMaterial && scene.Calls == previousCalls,
                "An unassigned original container did not use the explicit local atlas binding");
            var restored = Own(ScriptableObject.CreateInstance<NativeAppearanceAtlasAsset>());
            JsonUtility.FromJsonOverwrite(JsonUtility.ToJson(local), restored);
            Check(restored.SourceGuid == local.SourceGuid && restored.LocalSourceAtlas == localSource,
                "Local/native atlas binding fields changed during serialization");
            Check(restored.MaterialCount == 1 && scene.Calls == previousCalls,
                "Restored original atlas proxy no longer loads from its local binding");
            var work = Environment.GetEnvironmentVariable("ZJCS_APPEARANCE_ATLAS_VALIDATION_DIR");
            File.WriteAllText(Path.Combine(work, "appearance-atlas-runtime-result.json"), "{\"passed\":true,\"checks\":" + checks + "}");
            Debug.Log("Current original appearance atlas proxy checks passed: " + checks);
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        finally
        {
            HomeHudResourceScope.ActiveSceneLoader = previous;
            for (int i = owned.Count - 1; i >= 0; i--) if (owned[i]) Object.DestroyImmediate(owned[i]);
            owned.Clear();
        }
    }
}
