using System;
using Spine.Unity;
using UnityEngine;
using Zjcs.Official.AppearanceAtlasAssets;
using Zjcs.Official.HomeHudUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.NativeSpine
{
    // An explicit local binding for the original GUID. The inherited official
    // atlas proxy still decides lazy loading, caching, delegation and Clear.
    public sealed class NativeAppearanceAtlasAsset : AppearanceAtlasAsset
    {
        [SerializeField] private SpineAtlasAsset mLocalSourceAtlas;
        public SpineAtlasAsset LocalSourceAtlas => mLocalSourceAtlas;

        private void OnEnable() => BindResourceLoader(new Loader(this));

        private sealed class Loader : IHomeHudResourceLoader
        {
            private readonly NativeAppearanceAtlasAsset owner;
            internal Loader(NativeAppearanceAtlasAsset owner) { this.owner = owner; }
            public IHomeHudAssetHandle<T> LoadAssetByGuid<T>(string guid) where T : Object
            {
                if (guid != owner.SourceGuid || !(owner.mLocalSourceAtlas is T asset))
                    throw new InvalidOperationException("The original atlas GUID has no local source binding: " + guid);
                return new Handle<T>(asset);
            }
            public IHomeHudAssetHandle<T> LoadAssetAsyncByGuid<T>(string guid) where T : Object
                => LoadAssetByGuid<T>(guid);
        }

        private sealed class Handle<T> : IHomeHudAssetHandle<T> where T : Object
        {
            private T asset;
            internal Handle(T asset) { this.asset = asset; }
            public bool IsValid => asset;
            public int Status => IsValid ? 2 : 0;
            public T Result => asset;
            public T WaitForAsyncComplete() => asset;
            public event Action<IHomeHudAssetHandle<T>> Completed { add { value?.Invoke(this); } remove { } }
            public void Dispose() { asset = null; }
        }
    }
}
