using System;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.TreasureUI
{
    // Treasure-specific inputs for the shared original native material pool.
    public sealed class OfflineTreasureMaterialServices : OfflineNativeMaterialIcons
    {
        public OfflineTreasureMaterialServices(OfflineTreasurePromoteAssets assets, OfflineTreasureDetailConfiguration configuration,
            Transform root, Func<GameObject, Transform, bool, bool, GameObject> instantiate)
            : base(assets.IconConfig, id => configuration.GetItem(id), item => configuration.GetItem(item.ClassId).ItemType,
                  type => TypePrefab(assets, type), id => IdPrefab(assets, id), root, instantiate, assets.LightRed) { }
        private static GameObject TypePrefab(OfflineTreasurePromoteAssets assets, int type)
        {
            var entry = assets.ItemTypes.FirstOrDefault(row => row.Id == type);
            var prefab = entry == null ? assets.DefaultIconPrefab : entry.Prefab;
            return prefab ? prefab : throw new InvalidOperationException("Bind the original material icon type: " + type);
        }
        private static GameObject IdPrefab(OfflineTreasurePromoteAssets assets, int id)
        {
            var entry = assets.ItemOverrides.FirstOrDefault(row => row.Id == id);
            if (entry == null) return null;
            return entry.Prefab ? entry.Prefab : throw new InvalidOperationException("Bind the original material ID override: " + id);
        }
    }
}
