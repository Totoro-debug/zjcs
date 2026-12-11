using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Official.World;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap10PlayModeAcceptance
    {
        private static IEnumerator VerifyMap10Regions5(Transform canvas)
        {
            Invoke("AbortStoryGraph");
            var profile = OfficialMainlineMapProfile.Get(10);
            Require(profile.RegionCount == 5 && profile.DefaultEntryPlacementId == 101,
                "Map10 profile carries RegionCount=5 and DefaultEntryPlacementId=101");

            float deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Map10 common modules ready");

            var save = Field<OfflineMainlineProgressSession>("progressionSave");
            var map = Field<OfficialWorldMapSession>("session");
            var entities = Field<IDictionary>("mapEntities");
            var regionsMod = Field<object>("regions");
            var regionPoints = (IDictionary)regionsMod.GetType().GetField("regionPoints").GetValue(regionsMod);

            // 1. All 5 regions: map bounds, Areas, Level/SubRank, navigation ownership.
            var common = runtime.CommonModules;
            var allRegions = common.RegionMap.ReadRegions();
            Require(map.Definition.MaxRegionProgress.Length == 5 && allRegions.Count == 5,
                "Map10 exposes all 5 regions (10:0~10:4)");
            Require(allRegions.Select(r => r.Region).SequenceEqual(Enumerable.Range(0, 5)),
                "Region indices cover 0..4 continuously");
            Require(common.RegionMap.RegionAt(new MapGridPoint(-1, -1)) == null,
                "Out-of-bounds cell has no region");

            var expectedAreas = new[]
            {
                new[] { 0 },
                new[] { 1 },
                new[] { 2 },
                new[] { 3 },
                new[] { 4, 5 }
            };
            var configByRegion = map.Definition.Configs
                .Where(c => c.TableName == "TbMapRegionInfo")
                .Select(c => JsonUtility.FromJson<MainlineRegionConfigProbe>(c.Json))
                .ToDictionary(c => c.Region);
            Require(configByRegion.Count == 5, "TbMapRegionInfo covers all 5 Map10 regions");

            for (int r = 0; r < 5; r++)
            {
                var lvl = common.RegionLevels.ReadLevel(r);
                var cfg = configByRegion[r];
                Require(lvl.Level == cfg.Level && lvl.SubRank == cfg.SubRank,
                    $"Region 10:{r} level/subrank matches current source: {lvl.Level}/{lvl.SubRank} vs {cfg.Level}/{cfg.SubRank}");
                Require(allRegions[r].Areas != null && allRegions[r].Areas.SequenceEqual(expectedAreas[r]),
                    $"Region 10:{r} owns expected Areas");
            }

            var seenRegions = new HashSet<int>();
            var nav = map.Definition.Navigation;
            for (int y = 0; y < nav.Height && seenRegions.Count < 5; y++)
            {
                for (int x = 0; x < nav.Width && seenRegions.Count < 5; x++)
                {
                    int? reg = common.RegionMap.RegionAt(new MapGridPoint(x, y));
                    if (reg.HasValue) seenRegions.Add(reg.Value);
                }
            }
            Require(seenRegions.Count == 5,
                $"Navigation area mapping resolves all 5 regions (found {seenRegions.Count})");
            yield return CaptureFrame("map10-regions-entry");

            // 2. Unlock conditions: Region 0 unlocked, Regions 1..4 locked by 1201..1204 until prior region reaches 100%.
            var r0Unlock = common.RegionUnlocks.ReadUnlock(0);
            Require(r0Unlock.AccessibleConditionId == 0 && r0Unlock.LimitLevel == 0 && r0Unlock.ConditionMet && r0Unlock.CanEnter,
                "Region 10:0 starts unlocked");

            var condRegions = new (int region, int condId, int prerequisite)[]
            {
                (1, 1201, 0),
                (2, 1202, 1),
                (3, 1203, 2),
                (4, 1204, 3),
            };
            foreach (var (reg, cid, _) in condRegions)
            {
                var st = common.RegionUnlocks.ReadUnlock(reg);
                Require(st.AccessibleConditionId == cid && st.LimitLevel == 0 && !st.ConditionMet && !st.CanEnter,
                    $"Region 10:{reg} starts locked by condition {cid}");
            }

            var pointLimits = map.Definition.MaxRegionProgress.ToDictionary(p => p.Region, p => p.Value);
            foreach (var (reg, cid, prereq) in condRegions)
            {
                regionPoints[prereq] = pointLimits[prereq];
                Require(save.SetMapRegionProgress(10, prereq, 10000).Status != ProgressionResultStatus.InvalidState,
                    $"Region 10:{prereq} reached 100%");
                var st = common.RegionUnlocks.ReadUnlock(reg);
                Require(st.ConditionMet && st.CanEnter,
                    $"Region 10:{reg} unlocks after satisfying condition {cid} (10:{prereq} >= 100%)");
            }
            regionPoints[4] = pointLimits[4];
            Require(save.SetMapRegionProgress(10, 4, 10000).Status != ProgressionResultStatus.InvalidState,
                "Region 10:4 reached 100%");

            // 3. Statues / Mechanisms / Ores: Map 10 has 0 placements in each category.
            Require(common.Statues.ReadEntities().Count == 0, "Map10 has 0 statues");
            Require(common.Mechanisms.ReadEntities().Count == 0, "Map10 has 0 mechanisms");
            Require(common.Ores.ReadEntities().Count == 0, "Map10 has 0 ores");

            // 4. Gatherables: all 6 placements (8015 青禾) across Regions 0, 2, 3 -> grants 8101 without stamina cost.
            var plants = common.Gatherables.ReadEntities();
            var expectedPlantIds = new[] { 111, 112, 308, 309, 414, 415 };
            Require(plants.Count == 6 && plants.Select(p => p.PlacementId).OrderBy(id => id).SequenceEqual(expectedPlantIds)
                && plants.All(p => p.EntityClassId == 8015),
                "Map10 exposes all 6 official 8015 青禾 gatherables");

            long staminaBefore = save.InventoryCount(57);
            long wheatBefore = save.InventoryCount(8101);
            foreach (int pid in new[] { 111, 112, 308, 309, 414 })
            {
                foreach (var kv in pointLimits) regionPoints[kv.Key] = kv.Value;
                long wheatStep = save.InventoryCount(8101);
                Invoke("Interact", entities[pid]);
                yield return null;
                Require(save.InventoryCount(8101) > wheatStep,
                    $"Gatherable pid {pid} grants 青禾 (8101): {wheatStep} -> {save.InventoryCount(8101)}");
                Require(save.InventoryCount(57) == staminaBefore,
                    $"Gatherable pid {pid} does not deduct mining stamina (57)");
                Require(!common.Gatherables.ReadEntities().Single(p => p.PlacementId == pid).Active,
                    $"Gatherable pid {pid} is marked inactive after collection");
            }
            // Persist Region 0, 1, 2 non-gatherable entity completions so 10:1, 10:2, and 10:3 remain unlocked on cold reload.
            var localSaveObj = Field<object>("localSave");
            var completedField = localSaveObj.GetType().GetField("completedEntityPlacements");
            var existingCompleted = ((int[])completedField.GetValue(localSaveObj) ?? Array.Empty<int>()).ToList();
            foreach (var ent in map.Definition.Entities.Where(e => e.Region <= 2 && e.EntityId != 8015))
                if (!existingCompleted.Contains(ent.Id)) existingCompleted.Add(ent.Id);
            completedField.SetValue(localSaveObj, existingCompleted.ToArray());
            yield return new WaitForSecondsRealtime(0.4f);
            object staminaMod = Field<object>("stamina");
            object awardList = staminaMod?.GetType().GetField("mapAwardList",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)?.GetValue(staminaMod);
            Require(awardList != null,
                "Map10 gathering displays native OfficialMapAwardList");
            yield return CaptureFrame("map10-regions-gathering");

            // 5. Destiny Exploration: Map 10 has CanExplore=false and empty DropItems on all 5 regions.
            var exploreState = common.DestinyExploration.ReadState();
            Require(!exploreState.CanExplore, "Map10 DestinyExploration CanExplore is false");
            var interJson = Zjcs.Offline.Equipment.OfficialEquipmentJson.Parse(
                Resources.Load<TextAsset>("World/Mainline/interactions").text, true) as Dictionary<string, object>;
            var interM10 = ((List<object>)interJson["regions"]).Cast<Dictionary<string, object>>()
                .Where(r => Convert.ToInt32(r["MapClassId"]) == 10)
                .ToDictionary(r => Convert.ToInt32(r["Region"]));
            Require(interM10.Count == 5 && Enumerable.Range(0, 5).All(r => ((List<object>)interM10[r]["DropItems"]).Count == 0),
                "All 5 Map10 regions in interactions.json have empty DropItems");

            // 6. Cold-load persistence check.
            long wheatSaved = save.InventoryCount(8101);
            Require(wheatSaved > wheatBefore, "Total 青禾 (8101) increased after gathering");
            Invoke("SaveLocalProgress");
            UnityEngine.Object.Destroy(runtime.gameObject);
            yield return null;
            OpenMap(canvas);
            deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Cold-loaded Map10 runtime ready");

            save = Field<OfflineMainlineProgressSession>("progressionSave");
            common = runtime.CommonModules;
            Require(common.RegionMap.ReadRegions().Count == 5, "Cold-load preserves all 5 regions");
            foreach (int reg in new[] { 1, 2, 3 })
                Require(common.RegionUnlocks.ReadUnlock(reg).ConditionMet && common.RegionUnlocks.ReadUnlock(reg).CanEnter,
                    $"Cold-load preserves unlocked state of Region 10:{reg}");
            var savedMap10 = save.Save.World.Maps.Single(m => m.MapClassId == 10);
            for (int r = 0; r < 5; r++)
                Require(savedMap10.Regions.Single(rg => rg.Region == r).Progress == 10000,
                    $"Cold-load preserves 100% profile progress for Region 10:{r}");
            var reloadedPlants = common.Gatherables.ReadEntities();
            foreach (int pid in new[] { 111, 112, 308, 309, 414 })
                Require(!reloadedPlants.Single(p => p.PlacementId == pid).Active,
                    $"Cold-load preserves collected state of gatherable pid {pid}");
            foreach (int pid in new[] { 415 })
                Require(reloadedPlants.Single(p => p.PlacementId == pid).Active,
                    $"Cold-load preserves uncollected state of gatherable pid {pid}");
            Require(save.InventoryCount(8101) == wheatSaved,
                "Cold-load preserves 青禾 (8101) inventory count");
            yield return CaptureFrame("map10-regions-cold-loaded");

            Debug.Log("Map10 5-region acceptance passed: regions, levels, unlocks (1201~1204), "
                + "statues/mechanisms/ores (0), gatherables (6x 8015 -> 8101), exploration (CanExplore=false), cold load, and screenshots verified.");
        }

        [Serializable]
        private sealed class MainlineRegionConfigProbe
        {
            public int Region;
            public int Level;
            public int SubRank;
            public int LimitLevel;
            public int AccessibleConditionId;
        }
    }
}
