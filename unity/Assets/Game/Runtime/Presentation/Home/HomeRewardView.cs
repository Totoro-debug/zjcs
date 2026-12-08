using System;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    // NativeFurniture owns the original pickup hierarchy and its local save binding.
    public sealed class HomeRewardView
    {
        readonly HomeFeatureRuntime host;
        public HomeRewardView(HomeFeatureRuntime host, HomeAssetCatalog catalog, Transform parent)
        { this.host = host ?? throw new ArgumentNullException(nameof(host)); }
        public int Count => host.NativeRandomRewardCount;
        public void Refresh() => host.SynchronizeNativeRandomRewards();
        public int HitTest(Vector2 world) => -1; // Original colliders use the native input module.
        public void Dispose() { }
    }
}
