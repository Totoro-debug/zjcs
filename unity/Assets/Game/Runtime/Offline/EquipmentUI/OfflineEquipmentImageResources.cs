using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeHudUI;

namespace Zjcs.Offline.EquipmentUI
{
    // ResourceLoader.LoadSprite accepts an image address; recovered catalogs
    // may store that address or its actual Assets/Image/*.png manifest path.
    // Both lookups resolve the same bound original asset, without replacement.
    public sealed class OfflineEquipmentImageResources : IProfessionImageResourceLoader, IHomeHudResourceLoader
    {
        private readonly IProfessionImageResourceLoader[] sources;
        public OfflineEquipmentImageResources(params IProfessionImageResourceLoader[] sources)
        {
            if (sources == null || sources.Length == 0 || Array.Exists(sources, value => value == null))
                throw new ArgumentException("Original equipment image loaders are required.");
            this.sources = sources;
        }
        public IProfessionAssetOperation<T> LoadAsset<T>(string path) where T : UnityEngine.Object
        {
            var paths = new List<string> { path };
            if (typeof(T) == typeof(Sprite))
            {
                string absolute = path.StartsWith("Assets/", StringComparison.Ordinal) ? path : "Assets/Image/" + path;
                if (!paths.Contains(absolute)) paths.Add(absolute);
                string variant = absolute.EndsWith(".png", StringComparison.Ordinal) ? absolute.Substring(0, absolute.Length - 4) : absolute + ".png";
                if (!paths.Contains(variant)) paths.Add(variant);
            }
            IProfessionAssetOperation<T> last = null;
            foreach (var source in sources)
            foreach (string address in paths)
            {
                last?.Dispose();
                last = source.LoadAsset<T>(address);
                if (last.Result) return last;
            }
            return last;
        }
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path) where T : UnityEngine.Object => LoadAsset<T>(path);
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid) where T : UnityEngine.Object
        {
            IProfessionAssetOperation<T> last = null;
            foreach (var source in sources)
            {
                last?.Dispose(); last = source.LoadAssetByGuid<T>(guid);
                if (last.Result) return last;
            }
            return last;
        }
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string guid) where T : UnityEngine.Object => LoadAssetByGuid<T>(guid);
        IHomeHudAssetHandle<T> IHomeHudResourceLoader.LoadAssetByGuid<T>(string guid)
            => new ProxyHandle<T>(LoadAssetByGuid<T>(guid));
        IHomeHudAssetHandle<T> IHomeHudResourceLoader.LoadAssetAsyncByGuid<T>(string guid)
            => new ProxyHandle<T>(LoadAssetAsyncByGuid<T>(guid));

        // The local catalog completes synchronously. ResourceAssetProxy uses
        // the original asset-handle status enum (Succeeded = 2), whereas the
        // shared profession resource interface uses its own status contract.
        private sealed class ProxyHandle<T> : IHomeHudAssetHandle<T> where T : UnityEngine.Object
        {
            private IProfessionAssetOperation<T> operation;
            public ProxyHandle(IProfessionAssetOperation<T> operation)
            {
                this.operation = operation;
                if (operation == null || !operation.Result)
                { operation?.Dispose(); throw new InvalidOperationException("The original equipment state sprite is unavailable."); }
            }
            public bool IsValid => operation != null && operation.IsValid;
            public int Status => IsValid ? 2 : 0;
            public T Result => operation?.Result;
            public T WaitForAsyncComplete() => Result;
            public event Action<IHomeHudAssetHandle<T>> Completed
            { add { if (IsValid) value?.Invoke(this); } remove { } }
            public void Dispose() { operation?.Dispose(); operation = null; }
        }
    }
}
