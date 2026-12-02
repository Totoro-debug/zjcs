using System;
using UnityEngine;
namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandNativeAssets : ScriptableObject
    {
        [Serializable] public sealed class PrefabEntry { public string AssetGuid; public GameObject Prefab; }
        public string Manifest;
        public GameObject MainlandPanel;
        public GameObject UICamera;
        public PrefabEntry[] Prefabs;
        public GameObject PrefabByGuid(string assetGuid)
        {
            foreach (var entry in Prefabs) if (entry.AssetGuid == assetGuid && entry.Prefab) return entry.Prefab;
            throw new InvalidOperationException("Unbound original mainland prefab: " + assetGuid);
        }
        public static MainlandNativeAssets LoadDefault()
        {
            var assets = Resources.Load<MainlandNativeAssets>("Mainland/MainlandNativeAssets");
            if (!assets || assets.Manifest != "911_156995" || !assets.MainlandPanel || !assets.UICamera || assets.Prefabs == null)
                throw new InvalidOperationException("The fixed-source native mainland selection assets are unavailable.");
            return assets;
        }
    }
}
