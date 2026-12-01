using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Offline.Progression
{
    public sealed partial class OfflineMainlineProgressSession
    {
        // Confirmed local replacement for the unavailable server creation
        // transaction: character and initial zero map progress commit together.
        public ProgressionResult ApplyCharacterInitialization(Action<OfflinePlayerProgress> mutation,
            int mapClassId, IReadOnlyList<int> regionIds, string eventId)
        {
            if (mutation == null || mapClassId <= 0 || regionIds == null || regionIds.Count == 0
                || string.IsNullOrWhiteSpace(eventId))
                return Result(ProgressionResultStatus.InvalidState, message: "Character initialization requires official map regions and a receipt.");
            if (Save.Player.AppliedCharacterEventIds.Contains(eventId)) return Result(ProgressionResultStatus.Unchanged);
            var regions = new SortedSet<int>(regionIds);
            if (regions.Count != regionIds.Count || regions.Min < 0)
                return Result(ProgressionResultStatus.InvalidState, message: "Initial map regions are invalid.");
            var next = Clone(Save);
            try
            {
                mutation(next.Player);
                var map = FindMap(next, mapClassId);
                if (map == null)
                {
                    map = new OfflineMapProgress { MapClassId = mapClassId };
                    foreach (int region in regions) map.Regions.Add(new OfflineRegionProgress { Region = region, Progress = 0 });
                    next.World.Maps.Add(map);
                }
                else if (!map.Regions.Select(region => region.Region).OrderBy(region => region).SequenceEqual(regions))
                    return Result(ProgressionResultStatus.InvalidState, message: "Saved initial map regions differ from the official map.");
                next.Player.AppliedCharacterEventIds.Add(eventId);
                if (!Validate(next, out _)) return Result(ProgressionResultStatus.InvalidState, message: "Character initialization produced an invalid save.");
            }
            catch (Exception error) { return Result(ProgressionResultStatus.InvalidState, message: error.Message); }
            return Commit(next, Result(ProgressionResultStatus.Applied));
        }
    }
}
