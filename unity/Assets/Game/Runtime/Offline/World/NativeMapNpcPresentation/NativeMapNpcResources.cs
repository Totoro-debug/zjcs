using System;
using System.Collections.Generic;
using System.Reflection;
using GConfig;
using Newtonsoft.Json;
using UnityEngine;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.EntityIndex;
using Zjcs.Official.MapDisplays;
using Zjcs.Official.World.Map13Entities;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeMapNpcPresentation
{
    // Exact source-address bindings. Selection, entity loading and display pools
    // continue to use the original implementations.
    public sealed class NativeMapNpcResources : IResourceLoader, IMapDisplayResourceLoader, IEntityIndexContext
    {
        [Serializable] private sealed class Catalog
        { public string Manifest, IndexResource; public Entry[] Entries; public EntityMapDisplayInfo[] DisplaySelectors; public AreaConfig AreaTable; }
        [Serializable] public sealed class AreaConfig { public string Resource, OriginalPath, Sha256; }
        [Serializable] private sealed class Entry
        { public int ClassId; public string Kind, OriginalPath, OriginalGuid, Resource; }
        private readonly Dictionary<string, Entry> entries = new Dictionary<string, Entry>(StringComparer.Ordinal);
        public EntityMapDisplayInfoParser Selector { get; }
        public int OpenHandles { get; private set; }
        private readonly string indexResource;
        public AreaConfig AreaTable { get; }

        public NativeMapNpcResources(string registryResource)
        {
            var asset = Resources.Load<TextAsset>(registryResource);
            if (!asset) throw new InvalidOperationException("Original map NPC registry is absent: " + registryResource);
            var catalog = JsonUtility.FromJson<Catalog>(asset.text);
            if (string.IsNullOrEmpty(catalog.Manifest) || catalog.Entries == null || catalog.DisplaySelectors == null)
                throw new InvalidOperationException("Original map NPC registry differs.");
            foreach (var entry in catalog.Entries)
            {
                if (!entry.OriginalPath.StartsWith("Assets/Prefabs/", StringComparison.Ordinal)
                    || !entry.OriginalPath.EndsWith(".prefab", StringComparison.Ordinal)
                    || string.IsNullOrEmpty(entry.Resource) || string.IsNullOrEmpty(entry.OriginalGuid))
                    throw new InvalidOperationException("Original map NPC address is incomplete.");
                entries.Add(entry.OriginalPath, entry);
            }
            Selector = new EntityMapDisplayInfoParser(); Selector.Load(catalog.DisplaySelectors);
            indexResource = catalog.IndexResource; AreaTable = catalog.AreaTable;
        }
        public string LoadText(string originalPath)
        {
            if (originalPath != "Assets/Config/EC/index.g.txt") throw new InvalidOperationException("Unbound original entity index: " + originalPath);
            var text = Resources.Load<TextAsset>(indexResource);
            return text ? text.text : throw new InvalidOperationException("Original entity index is absent.");
        }
        public Dictionary<string, int[]> Decode(string context) => JsonConvert.DeserializeObject<Dictionary<string, int[]>>(context);
        public void LoadMapConfiguration(NativeMap14SharedAssemblies shared, ConfigManager manager)
        {
            if (AreaTable == null) throw new InvalidOperationException("Original map area binding is absent.");
            var payload = Resources.Load<TextAsset>(AreaTable.Resource);
            if (!payload) throw new InvalidOperationException("Original map area table is absent.");
            NativeMap14SharedAssemblies.Verify(payload.bytes, AreaTable.Sha256);
            var type = shared.CommonType("MapAreaInfoParser");
            if (manager.GetParser(type) != null) return;
            var factory = FileLoader.sFileLoader; var loader = manager.FileLoader; var transform = manager.PathTransformFunc;
            try
            {
                FileLoader.SetupFileLoader(new DefaultFileLoader()); manager.Initialize("", false, 0);
                manager.PathTransformFunc = path => path == AreaTable.OriginalPath ? AreaTable.Resource + ".bytes"
                    : throw new InvalidOperationException("Unbound original map area path: " + path);
                manager.RegisterTypes(new[] { type });
                var parser = manager.GetParser(type) ?? throw new InvalidOperationException("Original map area parser registration failed.");
                var attribute = shared.CommonType("MapAreaInfo").GetCustomAttribute<ConfigAttribute>();
                var request = parser.Parse(attribute.LoadPhases, false) ?? throw new InvalidOperationException("Original map area phase was rejected.");
                manager.Wait(new[] { request });
                if (!request.Success) throw new InvalidOperationException("Original map area parsing failed.");
                parser.PostParse();
            }
            finally
            {
                FileLoader.SetupFileLoader(loader);
                try { manager.Initialize("", false, 0); manager.PathTransformFunc = transform; }
                finally { FileLoader.SetupFileLoader(factory); }
            }
        }
        private GameObject Load(string path, string kind = null)
        {
            if (!entries.TryGetValue(path, out var entry) || kind != null && entry.Kind != kind)
                throw new InvalidOperationException("Original map NPC prefab has not been migrated: " + path);
            var prefab = Resources.Load<GameObject>(entry.Resource);
            if (!prefab) throw new InvalidOperationException("Original map NPC prefab is absent: " + entry.Resource);
            return prefab;
        }
        public AssetOperationHandle<T> LoadAssetAsync<T>(string path) where T : UnityEngine.Object
        {
            if (typeof(T) != typeof(GameObject)) throw new NotSupportedException("Original NPC entity loader requires GameObject prefabs.");
            var prefab = Load(path, "root"); OpenHandles++;
            return new AssetLease<T>((T)(UnityEngine.Object)prefab, () => OpenHandles--);
        }
        public MapDisplayAssetLease LoadPrefab(string path)
        {
            var prefab = Load("Assets/Prefabs/" + path + ".prefab", "view"); OpenHandles++;
            return new DisplayLease(prefab, () => OpenHandles--);
        }
        private sealed class AssetLease<T> : AssetOperationHandle<T> where T : UnityEngine.Object
        {
            private T asset; private Action release;
            public AssetLease(T value, Action release) { asset = value; this.release = release; }
            public override T Result => asset;
            public override int Status => asset ? 2 : 0;
            public override event Action<AssetOperationHandle<T>> Completed
            { add { if (asset) value?.Invoke(this); } remove { } }
            public override void Dispose() { var callback = release; release = null; asset = null; callback?.Invoke(); }
        }
        private sealed class DisplayLease : MapDisplayAssetLease
        {
            private GameObject asset; private Action release;
            public DisplayLease(GameObject value, Action release) { asset = value; this.release = release; }
            public override GameObject Result => asset;
            public override bool IsValid => asset;
            public override int Status => asset ? 2 : 0;
            public override void Dispose() { var callback = release; release = null; asset = null; callback?.Invoke(); }
        }
    }
}
