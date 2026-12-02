using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.TreasureTaskRules;

namespace Zjcs.Offline.Progression
{
    public static class OfflineTreasureTaskProgress
    {
        private static OfflineTreasureTaskCatalog catalog;

        // Called on the cloned candidate before serialization. No writes or callbacks escape a failed transaction.
        public static void Synchronize(OfflinePlayerProgress player)
        {
            var properties = player.CharacterProperties;
            if (player.Inventory.Count == 0) return;
            catalog ??= OfflineTreasureTaskCatalog.LoadDefault();
            var counts = new OfflineTreasureTaskPlayer(() => player);
            var inventory = new HashSet<int>(player.Inventory.Select(row => row.ItemId));
            foreach (int id in catalog.TaskClassIds)
            {
                if (!inventory.Contains(id)) continue;
                var state = properties.Treasures.FirstOrDefault(row => row.ClassId == id);
                if (state == null) properties.Treasures.Add(state = new OfflineCharacterTreasure { ClassId = id });
                state.HitCount = unchecked((int)catalog.GetCurrentCount(id, counts).Value);
            }
        }
    }
}
