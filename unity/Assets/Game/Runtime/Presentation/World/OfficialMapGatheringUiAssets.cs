using System;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    // Additional original item bindings shared by every map's award list.
    public sealed class OfficialMapGatheringUiAssets : ScriptableObject
    {
        public int[] itemIds, qualityIds;
        public string[] itemNames, itemTemplates;
        public Sprite[] itemSprites, qualitySprites;
        public int Index(int item) => Array.IndexOf(itemIds, item);
        public static OfficialMapGatheringUiAssets Load() => Resources.Load<OfficialMapGatheringUiAssets>("World/MapModules/GatheringItems")
            ?? throw new InvalidOperationException("Original shared gathering item bindings are missing.");
    }
}
