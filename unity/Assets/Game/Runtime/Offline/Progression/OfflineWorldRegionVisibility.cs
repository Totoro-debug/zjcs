using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Offline.Progression
{
    // Public status is derived from the visited map's original default and
    // persisted goddess activations. Unlocking a map alone does not visit it.
    public static class OfflineWorldRegionVisibility
    {
        public static bool IsPublic(OfflineWorldProgress world, int mapClassId, int region,
            IReadOnlyList<int> originalRegionIds, bool defaultPublic)
        {
            if (world == null) throw new ArgumentNullException(nameof(world));
            var map = world.Maps.FirstOrDefault(value => value.MapClassId == mapClassId);
            if (region < 0 || map == null || region >= map.Regions.Count) return false;
            if (originalRegionIds == null || !map.Regions.Select(value => value.Region).OrderBy(value => value)
                    .SequenceEqual(originalRegionIds.OrderBy(value => value)))
                throw new InvalidOperationException("Saved region coverage differs from the original visited map: " + mapClassId);
            return defaultPublic || world.ActivatedGoddessRegions.Any(value => value.MapClassId == mapClassId && value.Region == region);
        }
    }
}
