using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.NativeResourcePacks
{
    // The resource lookup boundary changes storage only. Native prefab hierarchies,
    // component bindings, shaders and serialized gameplay values stay in Unity's format.
    // Indexed addresses must be omitted from the Player's built-in Resources.
    public sealed class NativeResourcePackScope : ResourcesAPI, IDisposable
    {
        public const string DirectoryName = "NativeResourcePacks";
        public const string IndexFileName = "index.json";
        public const string RequirementResource = "NativeResourcePacks/required";
        private readonly ResourcesAPI previous;
        private readonly string directory;
        private readonly Dictionary<string, NativeResourceEntry> resources = new Dictionary<string, NativeResourceEntry>(StringComparer.OrdinalIgnoreCase);
        private readonly Dictionary<string, NativeResourceBundle> records = new Dictionary<string, NativeResourceBundle>(StringComparer.Ordinal);
        private readonly Dictionary<string, AssetBundle> loaded = new Dictionary<string, AssetBundle>(StringComparer.Ordinal);
        private readonly HashSet<string> loading = new HashSet<string>(StringComparer.Ordinal);
        private readonly HashSet<int> ownedObjects = new HashSet<int>();
        private readonly Func<string, Type, Object> fallbackLoad;
        private readonly Func<string, Type, Object[]> fallbackLoadAll;
        private readonly Func<string, Type, ResourceRequest> fallbackAsync;
        private readonly Func<Type, Object[]> fallbackFindAll;
        private readonly Func<string, Shader> fallbackFindShader;
        private readonly Action<Object> fallbackUnload;
        private bool disposed;
        private static NativeResourcePackScope runtime;

        private sealed class Builtin : ResourcesAPI
        {
            public Object Read(string path, Type type) => base.Load(path, type);
            public Object[] ReadAll(string path, Type type) => base.LoadAll(path, type);
            public ResourceRequest ReadAsync(string path, Type type) => base.LoadAsync(path, type);
            public Object[] FindAll(Type type) => base.FindObjectsOfTypeAll(type);
            public Shader FindShader(string name) => base.FindShaderByName(name);
            public void Release(Object asset) => base.UnloadAsset(asset);
        }

        public NativeResourcePackScope(string indexPath, string expectedIndexSha256 = null)
        {
            if (overrideAPI is NativeResourcePackScope) throw new InvalidOperationException("Native resource packs are already installed.");
            directory = Path.GetDirectoryName(Path.GetFullPath(indexPath));
            byte[] bytes = File.ReadAllBytes(indexPath);
            if (expectedIndexSha256 != null && Digest(bytes) != expectedIndexSha256)
                throw new InvalidDataException("The local native resource index differs from the built game.");
            var manifest = JsonUtility.FromJson<NativeResourcePackManifest>(System.Text.Encoding.UTF8.GetString(bytes));
            if (manifest == null || manifest.format != 1 || manifest.unityVersion != Application.unityVersion
                || manifest.bundles == null || manifest.resources == null)
                throw new InvalidDataException("The native resource pack format or Unity version differs.");
            foreach (var bundle in manifest.bundles) {
                if (bundle == null || string.IsNullOrEmpty(bundle.name) || string.IsNullOrEmpty(bundle.file)
                    || Path.GetFileName(bundle.file) != bundle.file || Path.IsPathRooted(bundle.file)
                    || bundle.bytes <= 0 || bundle.sha256 == null || bundle.sha256.Length != 64
                    || records.ContainsKey(bundle.name)) throw new InvalidDataException("Invalid native resource bundle record.");
                records.Add(bundle.name, bundle);
            }
            foreach (var entry in manifest.resources) {
                if (entry == null || string.IsNullOrEmpty(entry.resource) || string.IsNullOrEmpty(entry.asset) || string.IsNullOrEmpty(entry.bundle)
                    || !records.ContainsKey(entry.bundle) || resources.ContainsKey(entry.resource))
                    throw new InvalidDataException("Invalid or duplicate native resource address.");
                resources.Add(entry.resource, entry);
            }
            previous = overrideAPI;
            if (previous == null) {
                var builtin = new Builtin();
                fallbackLoad = builtin.Read; fallbackLoadAll = builtin.ReadAll; fallbackAsync = builtin.ReadAsync;
                fallbackFindAll = builtin.FindAll; fallbackFindShader = builtin.FindShader; fallbackUnload = builtin.Release;
            }
            else {
                fallbackLoad = Bind<Func<string, Type, Object>>(previous, "Load", typeof(string), typeof(Type));
                fallbackLoadAll = Bind<Func<string, Type, Object[]>>(previous, "LoadAll", typeof(string), typeof(Type));
                fallbackAsync = Bind<Func<string, Type, ResourceRequest>>(previous, "LoadAsync", typeof(string), typeof(Type));
                fallbackFindAll = Bind<Func<Type, Object[]>>(previous, "FindObjectsOfTypeAll", typeof(Type));
                fallbackFindShader = Bind<Func<string, Shader>>(previous, "FindShaderByName", typeof(string));
                fallbackUnload = Bind<Action<Object>>(previous, "UnloadAsset", typeof(Object));
            }
            overrideAPI = this;
        }

        private static T Bind<T>(ResourcesAPI target, string name, params Type[] arguments) where T : Delegate
        {
            var method = target.GetType().GetMethod(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic,
                null, arguments, null) ?? throw new InvalidOperationException("Original resource provider method is missing: " + name);
            return (T)Delegate.CreateDelegate(typeof(T), target, method);
        }

        protected override Object Load(string path, Type type)
        {
            if (path == null || !resources.TryGetValue(path, out var entry)) return fallbackLoad(path, type);
            var bundle = GetBundle(entry.bundle);
            if (!bundle.Contains(entry.asset)) throw new InvalidDataException("Declared native resource is absent: " + path);
            var asset = bundle.LoadAsset(entry.asset, type);
            if (asset) ownedObjects.Add(asset.GetInstanceID());
            return asset;
        }

        protected override Object[] LoadAll(string path, Type type)
        {
            if (path == null) return fallbackLoadAll(path, type);
            string folder = path.TrimEnd('/');
            var result = new List<Object>(fallbackLoadAll(path, type) ?? Array.Empty<Object>());
            var seen = new HashSet<int>(result.Where(asset => asset).Select(asset => asset.GetInstanceID()));
            foreach (var pair in resources.OrderBy(pair => pair.Key, StringComparer.Ordinal)) {
                if (folder.Length != 0 && !pair.Key.Equals(folder, StringComparison.OrdinalIgnoreCase)
                    && !pair.Key.StartsWith(folder + "/", StringComparison.OrdinalIgnoreCase)) continue;
                foreach (var asset in GetBundle(pair.Value.bundle).LoadAssetWithSubAssets(pair.Value.asset, type))
                    if (asset && seen.Add(asset.GetInstanceID())) { result.Add(asset); ownedObjects.Add(asset.GetInstanceID()); }
            }
            return result.ToArray();
        }

        // Unity 2022.3 ResourceRequest.GetResult calls Resources.Load, so both
        // synchronous and asynchronous requests resolve the same declared asset.
        protected override ResourceRequest LoadAsync(string path, Type type)
            => path != null && resources.ContainsKey(path) ? base.LoadAsync(path, type) : fallbackAsync(path, type);
        protected override Object[] FindObjectsOfTypeAll(Type type) => fallbackFindAll(type);
        protected override Shader FindShaderByName(string name) => fallbackFindShader(name);
        protected override void UnloadAsset(Object asset)
        {
            if (asset && ownedObjects.Remove(asset.GetInstanceID())) base.UnloadAsset(asset);
            else fallbackUnload(asset);
        }

        private AssetBundle GetBundle(string name)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeResourcePackScope));
            if (loaded.TryGetValue(name, out var bundle)) return bundle;
            if (!records.TryGetValue(name, out var record) || !loading.Add(name))
                throw new InvalidDataException("Invalid native bundle dependency: " + name);
            try {
                foreach (string dependency in record.dependencies ?? Array.Empty<string>()) GetBundle(dependency);
                string path = Path.Combine(directory, record.file);
                if (!File.Exists(path) || new FileInfo(path).Length != record.bytes || DigestFile(path) != record.sha256)
                    throw new InvalidDataException("Native resource bundle is missing or changed: " + record.file);
                bundle = AssetBundle.LoadFromFile(path);
                if (!bundle) throw new InvalidDataException("Native Windows resource bundle cannot be loaded: " + record.file);
                loaded.Add(name, bundle); return bundle;
            }
            finally { loading.Remove(name); }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (overrideAPI == this) overrideAPI = previous;
            foreach (var bundle in loaded.Values) if (bundle) bundle.Unload(false);
            loaded.Clear(); ownedObjects.Clear();
        }

        public static string DigestFile(string path)
        {
            using var stream = File.OpenRead(path);
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }
        public static string Digest(byte[] bytes)
        {
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void Reset() { runtime?.Dispose(); runtime = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSplashScreen)]
        private static void Initialize()
        {
            if (Application.isEditor) return;
            var marker = Resources.Load<TextAsset>(RequirementResource);
            string index = Path.Combine(Application.streamingAssetsPath, DirectoryName, IndexFileName);
            if (!marker && !File.Exists(index)) return;
            var requirement = marker ? JsonUtility.FromJson<NativeResourcePackRequirement>(marker.text) : null;
            if (marker && (requirement == null || requirement.indexSha256 == null || requirement.indexSha256.Length != 64))
                throw new InvalidDataException("Native resource pack requirement is invalid.");
            runtime = new NativeResourcePackScope(index, requirement?.indexSha256);
        }
    }
}
