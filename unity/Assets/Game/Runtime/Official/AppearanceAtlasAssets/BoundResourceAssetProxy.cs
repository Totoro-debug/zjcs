using System;
using UnityEngine;
using Zjcs.Official.HomeHudUI;
using Object = UnityEngine.Object;

namespace Zjcs.Official.AppearanceAtlasAssets
{
    // The migrated framework proxy owns request, cache and completion behavior.
    // The local host supplies the unassigned scene's resource service only.
    [Serializable]
    public sealed class BoundResourceAssetProxy<T> : ResourceAssetProxy<T> where T : Object
    {
        [NonSerialized] public IHomeHudResourceLoader Loader;
        protected override IHomeHudResourceLoader ResourceLoader =>
            ContainerSource ? base.ResourceLoader : Loader ?? base.ResourceLoader;
    }
}
