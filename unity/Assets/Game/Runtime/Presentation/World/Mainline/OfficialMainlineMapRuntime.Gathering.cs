using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.World;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMapGatheringCatalog gatheringCatalog;
        private OfficialMapGatheringCatalog GatheringCatalog => gatheringCatalog ??= OfficialMapGatheringCatalog.Load();

        private bool TryCollectGatherable(Map10RuntimeEntity entity)
        {
            if (!MapModuleEntityKinds.IsGatherable(entity.TypeId)) return false;
            var site = GatheringCatalog.Find(mapClassId, entity.PlacementId);
            if (site == null || site.EntityClassId != entity.EntityClassId
                && !GatheringCatalog.Group(site.RefreshGroup).EntityIds.Contains(entity.EntityClassId))
                throw new InvalidOperationException("Gathering template does not match its official placement.");
            var result = exploration.ExploreService.CollectMapGatherable(GatheringCatalog, mapClassId,
                entity.PlacementId, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), out var awards);
#if UNITY_EDITOR || DEVELOPMENT_BUILD || ZJCS_MAINLINE_MODULE_VALIDATION
            if (Environment.GetCommandLineArgs().Contains("-verify-map-common-modules")
                || Environment.GetCommandLineArgs().Contains("-verify-map-gathering-countries"))
                UnityEngine.Debug.Log("COMMON_GATHER_ACTION map=" + mapClassId + " placement=" + entity.PlacementId
                    + " class=" + entity.EntityClassId + " status=" + result.Status);
#endif
            if (result.Status == ProgressionResultStatus.InvalidState) throw new InvalidOperationException(result.Message);
            if (site.RefreshInterval == 0 && (result.IsApplied || progressionSave.Save.World.CompletedEntityTags.Contains(
                OfficialMapGatheringCatalog.CompletionTag(mapClassId, entity.PlacementId)))) CompleteEntity(entity);
            else if (result.IsApplied) RefreshEntityActivity();
            if (result.IsApplied) stamina.ShowStaminaAward(awards);
            return true;
        }

        private void RestoreGatherables()
        {
            foreach (var template in GatheringCatalog.Data.templates.Where(v => v.MapClassId == mapClassId))
                entityTemplates[template.EntityClassId] = new Map10RuntimeEntityTemplate {
                    EntityClassId = template.EntityClassId,
                    Components = template.Components.Select(v => new Map10RuntimeTemplateComponent { Type = v.Type, Json = v.Json }).ToArray()
                };
            foreach (var entity in mapEntities.Values.Where(v => MapModuleEntityKinds.IsGatherable(v.TypeId)))
            {
                var oldGrid = entity.Grid;
                int oldClass = entity.EntityClassId;
                MainlineMapEntityRestore.RestoreGatherable(entity, GatheringCatalog, mapClassId, progressionSave.Save);
                if (oldClass == entity.EntityClassId && oldGrid.Equals(entity.Grid)) continue;
                ReleaseGatheringDisplay(entity.PlacementId);
                entityView.ReplaceRuntimeEntity(entity.PlacementId, entity.EntityClassId, entity.TypeId, entity.ModelPath, entity.Grid);
                mapGridVisibility?.SetEntityPosition(entity.PlacementId,
                    new Zjcs.Official.World.NativeTerrain.Common.Pos2d(entity.Grid.X, entity.Grid.Y));
            }
        }

        private void RefreshGatherables(long now)
        {
            if (!CommonModules.IsReady || mainlineSharedWorld?.IsReady != true) return;
            bool changed = false;
            foreach (var site in GatheringCatalog.Data.sites.Where(v => v.MapClassId == mapClassId && v.RefreshInterval > 0))
            {
                var state = progressionSave.Save.World.MapInteractions.SingleOrDefault(v => v.MapClassId == mapClassId && v.PlacementId == site.PlacementId);
                var entity = mapEntities[site.PlacementId];
                var placement = session.Definition.Entities.Single(v => v.Id == site.PlacementId);
                var flags = OriginalRegionStatus(entity.Region) == 2 ? placement.Public : placement.Private;
                if (flags?.Length < 1 || flags == null || !flags[0] || !regions.IsRegionAccessible(entity.Region)) continue;
                if (state == null && flags.Length > 1 && flags[1] || state != null && state.EntityClassId == 0)
                {
                    exploration.ExploreService.PrepareMapGatherableRefresh(GatheringCatalog, mapClassId, site.PlacementId, now);
                    state = progressionSave.Save.World.MapInteractions.Single(v => v.MapClassId == mapClassId && v.PlacementId == site.PlacementId);
                }
                if (state?.PendingRefresh != true || state.AvailableAt > now) continue;
                var occupied = new HashSet<MapGridPoint> { navigation.currentGrid };
                var presentation = CreateEntityPresentation();
                foreach (var other in mapEntities.Values)
                {
                    if (!ReadLiveEntityPresentation(presentation, other, out _).Active) continue;
                    var body = entityTemplates.TryGetValue(other.EntityClassId, out var template)
                        ? template.Components.FirstOrDefault(v => v.Type == "GridTransformComponent") : null;
                    var ranges = body == null ? null : JObject.Parse(body.Json)["BodyRangeInfos"] as JArray;
                    if (ranges == null || ranges.Count == 0) occupied.Add(other.Grid);
                    else foreach (var cell in ranges)
                        occupied.Add(new MapGridPoint(other.Grid.X + (int)cell["Pos"]["X"], other.Grid.Y + (int)cell["Pos"]["Y"]));
                }
                var group = GatheringCatalog.Group(site.RefreshGroup);
                var legal = new List<OfflineExplorePoint>();
                for (int y = site.Y - group.Radius; y <= site.Y + group.Radius; y++)
                    for (int x = site.X - group.Radius; x <= site.X + group.Radius; x++)
                    {
                        if ((x - site.X) * (x - site.X) + (y - site.Y) * (y - site.Y) > group.Radius * group.Radius) continue;
                        var point = new MapGridPoint(x, y);
                        if (!occupied.Contains(point) && OfficialMapNavigationView.TryGetCell(session.Definition.Navigation, x, y, out int area, out _)
                            && area == site.Area && session.Movement.IsFit(point)
                            && mainlineSharedWorld.CanCharacterStand(x, y) && GatheringCellReachable(site, x, y))
                            legal.Add(new OfflineExplorePoint(x, y));
                    }
                var result = exploration.ExploreService.RefreshMapGatherable(GatheringCatalog, mapClassId, site.PlacementId, now, legal);
                if (result.Status == ProgressionResultStatus.InvalidState) throw new InvalidOperationException(result.Message);
                if (!result.IsApplied) continue;
                // Publish each chosen cell before choosing another expired site.
                RestoreGatherables(); RefreshEntityActivity(); changed = true;
            }
            if (changed) SynchronizeOriginalMapEntities();
            RefreshGatheringDisplays();
        }

        private bool GatheringCellReachable(OfficialMapGatheringSite site, int x, int y)
        {
            if (site.X == x && site.Y == y) return true;
            // The original pathfinder may return the nearest reachable cell.
            // A standable tile across a blocked edge is not a legal spawn cell.
            int diameter = 2 * GatheringCatalog.Group(site.RefreshGroup).Radius + 1;
            var path = mainlineSharedWorld.FindCharacterPath(site.X, site.Y, x, y,
                maxSteps: diameter * diameter + 1);
            return path?.Length > 0 && path[path.Length - 1][0] == x && path[path.Length - 1][1] == y;
        }
    }
}
