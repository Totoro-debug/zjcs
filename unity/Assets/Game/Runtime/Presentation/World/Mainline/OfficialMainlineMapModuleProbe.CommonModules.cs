#if UNITY_EDITOR || DEVELOPMENT_BUILD || ZJCS_MAINLINE_MODULE_VALIDATION
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapModuleProbe
    {
        private MapGridPoint StatueApproach(int placement)
        {
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            var world = (MainlineSharedWorld)typeof(OfficialMainlineMapRuntime).GetField("mainlineSharedWorld", flags).GetValue(runtime);
            var stage = typeof(MainlineSharedWorld).GetMethod("NavigationStage", flags).Invoke(world, new object[] { placement });
            var grid = runtime.CommonModules.Statues.ReadEntities().Single(v => v.PlacementId == placement).Grid;
            foreach (object offset in (IEnumerable)stage.GetType().GetMethod("GetInteractionRange").Invoke(stage, null))
            {
                var point = new MapGridPoint(grid.X + (int)NativeMap14SharedPrefabs.Get(offset, "X"),
                    grid.Y + (int)NativeMap14SharedPrefabs.Get(offset, "Y"));
                if (mapSession.Movement.IsFit(point) && world.CanCharacterStand(point.X, point.Y)) return point;
            }
            throw new InvalidOperationException("The original statue has no standable interaction cell.");
        }

        private IEnumerator VerifyCommonGathering()
        {
            if (mapId == 11) { yield return VerifyRefreshingGathering(120, 8101, "gathering"); yield break; }
            var catalog = OfficialMapGatheringCatalog.Load();
            var plant = runtime.CommonModules.Gatherables.ReadEntities().First(v => v.Active && !v.Locked);
            var site = catalog.Find(mapId, plant.PlacementId);
            Require(site != null, "Live gathering placement has an indexed official stage");
            int rewardItem = catalog.Data.rewards.Single(v => v.MapClassId == mapId && v.Rule.Id == 170).Rule.IdList.Single();
            if (mapId == 10) Require(rewardItem == 8101, "Opening wheat uses the user-approved forest wheat rule");
            var target = plant.Grid;
            yield return At(target);
            float deadline = Time.realtimeSinceStartup + 30;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline) yield return null;
            var progress = Progress;
            long before = progress.InventoryCount(rewardItem), stamina = progress.InventoryCount(57);
            string localPath = Path.Combine(new ProfileSlotCatalog(root).GetSlotDirectory(slot), "map-" + mapId + "-save.json");
            byte[] beforeLocal = File.ReadAllBytes(localPath);
            Require(runtime.CommonModules.Gatherables.TryInteract(plant.PlacementId), "Public gathering entry accepts an in-range official stage; ready="
                + runtime.CommonModules.IsReady + "; position=" + Position.X + "," + Position.Y + "; plant=" + plant.PlacementId);
            deadline = Time.realtimeSinceStartup + 8;
            while (!progress.Save.World.CompletedEntityTags.Contains(OfficialMapGatheringCatalog.CompletionTag(mapId, plant.PlacementId))
                && Time.realtimeSinceStartup < deadline) { progress.Reload(); yield return null; }
            long count = progress.InventoryCount(rewardItem) - before;
            Require(count == 1 || count == 2, "Official wheat reward retains fractional count settlement");
            Require(progress.InventoryCount(57) == stamina && !runtime.CommonModules.Gatherables.ReadEntities()
                .Single(v => v.PlacementId == plant.PlacementId).Active, "Gathering completes without a stamina charge and disappears");
            yield return new WaitForSecondsRealtime(.65f);
            Require(FindObjectOfType<OfficialMapAwardList>() != null, "Gathering reuses the original animated award list");
            yield return Capture("map-" + mapId + "-gathering-award");
            long random = progress.Save.Player.InventoryRandomState;
            yield return ExitMap();
            // Simulate interruption after the profile transaction, before the
            // separate map snapshot. Both files belong to this isolated probe.
            File.WriteAllBytes(localPath, beforeLocal);
            Open(mapId, canvasRoot);
            yield return new WaitForSecondsRealtime(1);
            Require(!runtime.CommonModules.Gatherables.ReadEntities().Single(v => v.PlacementId == plant.PlacementId).Active
                && !runtime.CommonModules.Gatherables.TryInteract(plant.PlacementId), "Cold map restores a gathered plant from the profile receipt");
            var result = new OfflineWorldExplorationService(Progress).CollectMapGatherable(catalog, mapId,
                plant.PlacementId, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), out var duplicate);
            Require(result.Status == ProgressionResultStatus.Unchanged && duplicate.Count == 0
                && Progress.InventoryCount(rewardItem) == before + count && Progress.Save.Player.InventoryRandomState == random,
                "Repeated collection after cold reload grants no reward and consumes no random value");
            yield return Capture("map-" + mapId + "-gathering-cold");
        }

        private IEnumerator VerifyCommonMechanism()
        {
            const int id = 1503;
            var mechanism = runtime.CommonModules.Mechanisms.ReadEntities().Single(v => v.PlacementId == id);
            Require(mechanism.EntityClassId == 6503 && mechanism.State == 0, "Shared mechanism entry includes the original stage switch");
            var adjacent = new[] { new MapGridPoint(1, 0), new MapGridPoint(-1, 0), new MapGridPoint(0, 1), new MapGridPoint(0, -1) }
                .Select(v => mechanism.Grid + v).First(mapSession.Movement.IsFit);
            yield return At(adjacent);
            float deadline = Time.realtimeSinceStartup + 30;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline) yield return null;
            Require(runtime.CommonModules.Mechanisms.TryInteract(id), "Shared mechanism entry queues the original switch interaction");
            deadline = Time.realtimeSinceStartup + 8;
            while (runtime.CommonModules.Mechanisms.ReadEntities().Single(v => v.PlacementId == id).State == 0
                && Time.realtimeSinceStartup < deadline) yield return null;
            var completed = runtime.CommonModules.Mechanisms.ReadEntities().Single(v => v.PlacementId == id);
            yield return Capture("map-11-common-switch");
            Require(completed.State == 1 && completed.Active, "Original three-state switch advances and stays available; state="
                + completed.State + "; active=" + completed.Active + "; position=" + Position.X + "," + Position.Y
                + "; saved=" + MapSave.puzzleStates.FirstOrDefault(v => v.PlacementId == id)?.State);
            yield return Reopen();
            completed = runtime.CommonModules.Mechanisms.ReadEntities().Single(v => v.PlacementId == id);
            Require(completed.State == 1 && completed.Active, "Shared mechanism state survives a cold map reload");
        }

        private IEnumerator VerifyRefreshingGathering(int placement, int item, string label)
        {
            var catalog = OfficialMapGatheringCatalog.Load();
            var site = catalog.Find(mapId, placement);
            bool material = catalog.Template(mapId, site.EntityClassId).TypeId == 702;
            Require(site.RefreshInterval > 0, "Public gathering placement keeps its original refresh group");
            var initial = runtime.CommonModules.Gatherables.ReadEntities().Single(v => v.PlacementId == placement);
            yield return At(initial.Grid);
            float deadline = Time.realtimeSinceStartup + 30;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline) yield return null;
            var progress = Progress;
            long before = progress.InventoryCount(item), stamina = progress.InventoryCount(57);
            Require(runtime.CommonModules.Gatherables.TryInteract(placement), "Public gathering stage is available");
            yield return new WaitForSecondsRealtime(.65f);
            long first = progress.InventoryCount(item) - before;
            Require((material ? first == (initial.EntityClassId == catalog.Group(site.RefreshGroup).EntityIds.Last() ? 4 : 2)
                    : initial.EntityClassId == 8017 ? first == 2 || first == 3 : first == 1 || first == 2) && progress.InventoryCount(57) == stamina,
                "Public gathering settles the original item amount without mining stamina");
            var state = progress.Save.World.MapInteractions.Single(v => v.MapClassId == mapId && v.PlacementId == placement);
            long availableAt = state.AvailableAt, random = progress.Save.Player.InventoryRandomState;
            Require(state.Generation == 1 && !progress.Save.World.CompletedEntityTags.Contains(
                OfficialMapGatheringCatalog.CompletionTag(mapId, placement)), "Refreshing gathering saves a generation and deadline instead of permanent completion");
            Require(new OfflineWorldExplorationService(progress).CollectMapGatherable(catalog, mapId, placement,
                availableAt - 1, out var duplicate).Status == ProgressionResultStatus.NotReady && duplicate.Count == 0,
                "The same refresh generation cannot be collected during cooldown");
            Require(new OfflineWorldExplorationService(progress).RefreshMapGatherable(catalog, mapId, placement,
                availableAt, Array.Empty<OfflineExplorePoint>()).Status == ProgressionResultStatus.NotReady
                && progress.Save.Player.InventoryRandomState == random, "An occupied refresh range defers without consuming random state");
            if (material)
                Require(progress.ApplyInventoryTransaction("probe-rare-gathering-seed-" + mapId, save => {
                    save.Player.InventoryRandomState = 868196408185819180L;
                    foreach (var other in save.World.MapInteractions.Where(v => v.PendingRefresh && v.PlacementId != placement))
                        other.AvailableAt = availableAt + 120;
                }).IsApplied,
                    "Rare material refresh deterministic fixture");
            yield return Capture("map-" + mapId + "-" + label + "-award");
            var away = new[] { new MapGridPoint(site.X + 4, site.Y), new MapGridPoint(site.X - 4, site.Y),
                new MapGridPoint(site.X, site.Y + 4), new MapGridPoint(site.X, site.Y - 4) }.First(mapSession.Movement.IsFit);
            yield return At(away);
            yield return Reopen();
            progress = Progress;
            state = progress.Save.World.MapInteractions.Single(v => v.MapClassId == mapId && v.PlacementId == placement);
            Require(state.Generation == 1 && state.AvailableAt == availableAt && progress.InventoryCount(item) == before + first
                , "Cold reload preserves gathering cooldown and inventory");
            deadline = Time.realtimeSinceStartup + site.RefreshInterval + 30;
            while ((!runtime.CommonModules.IsReady || !runtime.CommonModules.Gatherables.ReadEntities().Single(v => v.PlacementId == placement).Active)
                && Time.realtimeSinceStartup < deadline) yield return null;
            state = Progress.Save.World.MapInteractions.Single(v => v.MapClassId == mapId && v.PlacementId == placement);
            int variant = state.EntityClassId, x = state.GridX, y = state.GridY;
            random = Progress.Save.Player.InventoryRandomState;
            var group = catalog.Group(site.RefreshGroup);
            Require(!state.PendingRefresh && group.EntityIds.Contains(variant)
                && (x - site.X) * (x - site.X) + (y - site.Y) * (y - site.Y) <= group.Radius * group.Radius,
                "Refresh commits an official weighted variant and an in-range empty cell");
            if (material) Require(variant == group.EntityIds.Last(), "Configured rare variant is selected");
            Require(runtime.GetComponentInChildren<OfficialMap10EntityView>().FindEntityObject(placement)
                .GetComponentsInChildren<SpriteRenderer>(true).Any(v => v.sprite && v.enabled && v.gameObject.activeInHierarchy),
                "Refreshed variant has its original native SpriteRenderer");
            yield return Capture("map-" + mapId + "-" + label + "-refreshed");
            yield return Reopen();
            state = Progress.Save.World.MapInteractions.Single(v => v.MapClassId == mapId && v.PlacementId == placement);
            var restored = runtime.CommonModules.Gatherables.ReadEntities().Single(v => v.PlacementId == placement);
            Require(state.EntityClassId == variant && state.GridX == x && state.GridY == y
                && restored.EntityClassId == variant && restored.Grid.Equals(new MapGridPoint(x, y))
                && Progress.Save.Player.InventoryRandomState == random, "Cold reload restores the committed variant and cell without rerolling");
            deadline = Time.realtimeSinceStartup + 30;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline) yield return null;
            Require(runtime.CommonModules.Gatherables.TryInteract(placement), "Refreshed gathering point accepts the next interaction");
            deadline = Time.realtimeSinceStartup + 45;
            int movementFrames = 0;
            while (Progress.Save.World.MapInteractions.Single(v => v.MapClassId == mapId && v.PlacementId == placement).Generation < 2
                && Time.realtimeSinceStartup < deadline) { movementFrames++; yield return null; }
            state = Progress.Save.World.MapInteractions.Single(v => v.MapClassId == mapId && v.PlacementId == placement);
            Require(state.Generation == 2 && Progress.InventoryCount(item) > before + first && Progress.InventoryCount(57) == stamina,
                "A new refresh generation grants one new harvest without reusing the old receipt; generation=" + state.Generation
                + "; player=" + Position.X + "," + Position.Y + "; target=" + state.GridX + "," + state.GridY
                + "; frames=" + movementFrames + "; item=" + Progress.InventoryCount(item) + "; before=" + (before + first));
            if (material) Require(Progress.InventoryCount(item) == before + first + 4, "Rare material uses its own original doubled reward rule");
            yield return Capture("map-" + mapId + "-" + label + "-second");
        }

        private IEnumerator VerifyPublicGathering()
        {
            yield return VerifyRefreshingGathering(145, 8101, "public-wheat");
            Progress.SetMapRegionProgress(11, 4, 10000);
            Progress.SetMapRegionProgress(11, 5, 10000);
            Require(Progress.RecordGoddessActivated(11, 5, "probe-public-material-region").IsApplied, "Public material region fixture");
            yield return VerifyRefreshingGathering(604, 40500, "public-material");
        }

        private IEnumerator VerifyGatheringCountries(Transform canvas, OfflineMainlineProgressSession progress)
        {
            var catalog = OfficialMapGatheringCatalog.Load();
            int[] countries = { 12, 13, 14 };
            int selected = countries.FirstOrDefault(map => Environment.GetCommandLineArgs().Contains("-verify-map-gathering-country-" + map));
            foreach (int map in selected == 0 ? countries : new[] { selected })
            {
                var definition = OfficialWorldMapAssetCatalog.LoadDefault().LoadMap(map).Definition;
                Require(progress.InitializeMap(map, definition.MaxRegionProgress.Select(v => v.Region).ToArray()).IsApplied,
                    "Country gathering fixture initializes the owning map before region progress");
                var policy = new OfficialMainlineRegionPolicy(definition, OfficialMainlineMapProfile.Get(map));
                int materialRegion = catalog.Data.sites.First(v => v.MapClassId == map
                    && catalog.Template(map, v.EntityClassId).TypeId == 702
                    && policy.regionConfigs[v.Region].AccessibleConditionId == 0
                    && definition.Entities.Any(entity => entity.TypeId == 202 && entity.Region == v.Region)).Region;
                foreach (int region in new[] { 0, materialRegion }.Distinct())
                {
                    Require(progress.SetMapRegionProgress(map, region, 10000).IsApplied,
                        "Country gathering fixture saves regional exploration");
                    if (definition.Entities.Any(v => v.TypeId == 202 && v.Region == region))
                        Require(progress.RecordGoddessActivated(map, region, "probe-gathering-public:" + map + ":" + region).IsApplied,
                            "Country gathering fixture activates an actual original goddess placement");
                }
                Open(map, canvas);
                float deadline = Time.realtimeSinceStartup + 120;
                while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline) yield return null;
                Require(runtime.CommonModules.IsReady, "Formal map is ready for its native gathering regression");
                deadline = Time.realtimeSinceStartup + 15;
                while (!runtime.CommonModules.Gatherables.ReadEntities().Any(v => v.Active && !v.Locked && v.TypeId == 702) && Time.realtimeSinceStartup < deadline) yield return null;
                var entity = runtime.CommonModules.Gatherables.ReadEntities().First(v => v.Active && !v.Locked && v.TypeId == 702);
                var template = catalog.Template(map, entity.EntityClassId);
                int item = catalog.Data.rewards.Single(v => v.MapClassId == map && template.RuleIds.Contains(v.Rule.Id) && v.Rule.CountList.Any(count => count > 0)).Rule.IdList.Single();
                yield return VerifyRefreshingGathering(entity.PlacementId, item, "country-material");
                Require(!runtime.CommonModules.DestinyExploration.ReadState().CanExplore
                    && !runtime.CommonModules.DestinyExploration.TryOpenConfirmation(1),
                    "A map without migrated exploration spawn data exposes no executable exploration entry");
                yield return ExitMap();
                progress.Reload();
            }
        }

        private void ValidateCommonModules(IMainlineMapModule module)
        {
            var common = module.CommonModules;
            var regions = common.RegionMap.ReadRegions();
            var definition = runtime.CurrentSession.Definition;
            Require(regions.Select(region => region.Region).SequenceEqual(definition.MaxRegionProgress.Select(region => region.Region).OrderBy(region => region)),
                "Public region module covers the same original regions as the live map");
            foreach (var record in definition.Configs.Where(record => record.TableName == "TbMapRegionInfo"))
            {
                var config = JsonUtility.FromJson<OfficialMainlineRegionConfig>(record.Json);
                var level = common.RegionLevels.ReadLevel(config.Region);
                Require(level.Level == config.Level && level.SubRank == config.SubRank,
                    "Region level and rank come from their own official fields");
                var unlock = common.RegionUnlocks.ReadUnlock(config.Region);
                Require(unlock.LimitLevel == config.LimitLevel && unlock.AccessibleConditionId == config.AccessibleConditionId
                    && unlock.LevelMet == (Progress.Save.Player.Level >= config.LimitLevel), "Personal access level is independent of region level");
            }
            Require(common.RegionMap.RegionAt(new MapGridPoint(-1, -1)) == null, "Outside terrain has no invented region");
            var currentRegion = common.RegionMap.RegionAt(Position);
            if (currentRegion.HasValue) Require(regions.Any(region => region.Region == currentRegion), "Player grid resolves through original area ownership");
            var ores = common.Ores.ReadEntities();
            var plants = common.Gatherables.ReadEntities();
            Require(ores.All(entity => MapModuleEntityKinds.IsOre(entity.TypeId))
                && plants.All(entity => MapModuleEntityKinds.IsGatherable(entity.TypeId))
                && !ores.Select(entity => entity.PlacementId).Intersect(plants.Select(entity => entity.PlacementId)).Any(),
                "Ore and gathering modules use distinct official placement types");
            Require(common.Statues.ReadEntities().All(entity => MapModuleEntityKinds.IsStatue(entity.TypeId)), "Statues use original placement identity");
            Require(common.Mechanisms.ReadEntities() != null, "Mechanisms read the restored puzzle session");
            Require(!common.Ores.TryInteract(-1) && !common.Gatherables.TryInteract(-1)
                && !common.Statues.TryInteract(-1) && !common.Mechanisms.TryInteract(-1), "Invalid placements never enqueue interaction");
            if (ores.Count != 0) Require(!common.Gatherables.TryInteract(ores[0].PlacementId), "Gathering module rejects an ore placement");
            if (plants.Count != 0) Require(!common.Ores.TryInteract(plants[0].PlacementId), "Ore module rejects a plant placement");
            Require(!common.DestinyExploration.TryOpenConfirmation(0), "Invalid exploration count cannot open a transaction");
            Require(common.DestinyExploration.ReadState().TotalCount == Progress.Save.World.Exploration.TotalCount,
                "Exploration module borrows the same persisted character state");
            var policy = new OfficialMainlineRegionPolicy(definition, module.Profile);
            foreach (var config in policy.regionConfigs.Values.Where(config => config.LimitLevel > 0))
            {
                var points = policy.regionPointLimits.ToDictionary(pair => pair.Key, pair => pair.Value);
                Require(!policy.IsEnterable(config.Region, config.LimitLevel - 1, points, _ => 100, _ => 2, _ => true),
                    "Personal level below LimitLevel stays locked even with completed exploration");
                Require(policy.IsEnterable(config.Region, config.LimitLevel, points, _ => 100, _ => 2, _ => true)
                    == policy.IsAccessible(config.Region, points, _ => 100, _ => 2, _ => true),
                    "Reaching LimitLevel preserves the original remaining condition");
            }
            Debug.Log("COMMON_MAP_MODULES_CHECKED " + module.MapClassId);
        }
    }
}
#endif
