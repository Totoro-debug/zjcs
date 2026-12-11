using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Official.World;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11PlayModeAcceptance
    {
        private static IEnumerator VerifyMap11Regions77(Transform canvas)
        {
            Invoke("AbortStoryGraph");
            var profile = OfficialMainlineMapProfile.Get(11);
            Require(profile.RegionCount == 77 && profile.RegionShadowCount == 73 && profile.HasRegionFog,
                "Map11 profile carries RegionCount=77 and RegionShadowCount=73");

            float deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Map11 common modules ready");

            var save = Field<OfflineMainlineProgressSession>("progressionSave");
            var map = Field<OfficialWorldMapSession>("session");
            var entities = Field<IDictionary>("mapEntities");
            var regionsMod = Field<object>("regions");
            var regionPoints = (IDictionary)regionsMod.GetType().GetField("regionPoints").GetValue(regionsMod);
            var regionFog = regionsMod.GetType().GetField("regionFog").GetValue(regionsMod) as OfficialMainlineRegionFog;

            int EntityState(int placementId)
            {
                object entity = entities[placementId];
                return (int)entity.GetType().GetField("State").GetValue(entity);
            }

            // 1. All 77 regions: map bounds, Level/SubRank, navigation ownership, fog shadows.
            var common = runtime.CommonModules;
            var allRegions = common.RegionMap.ReadRegions();
            Require(map.Definition.MaxRegionProgress.Length == 77 && allRegions.Count == 77,
                "Map11 exposes all 77 regions (11:0~11:76)");
            Require(allRegions.Select(r => r.Region).SequenceEqual(Enumerable.Range(0, 77)),
                "Region indices cover 0..76 continuously");
            Require(regionFog != null && regionFog.ShadowCount == 73,
                "Native region fog mounts 73 region shadows");
            Require(common.RegionMap.RegionAt(new MapGridPoint(-1, -1)) == null,
                "Out-of-bounds cell has no region");

            var configByRegion = map.Definition.Configs
                .Where(c => c.TableName == "TbMapRegionInfo")
                .Select(c => JsonUtility.FromJson<MainlineRegionConfigProbe>(c.Json))
                .ToDictionary(c => c.Region);
            Require(configByRegion.Count == 77, "TbMapRegionInfo covers all 77 Map11 regions");

            for (int r = 0; r < 77; r++)
            {
                var lvl = common.RegionLevels.ReadLevel(r);
                var cfg = configByRegion[r];
                Require(lvl.Level == cfg.Level && lvl.SubRank == cfg.SubRank,
                    $"Region 11:{r} level/subrank matches current source: {lvl.Level}/{lvl.SubRank} vs {cfg.Level}/{cfg.SubRank}");
                Require(allRegions[r].Areas != null && allRegions[r].Areas.Count > 0,
                    $"Region 11:{r} owns valid map areas");
            }

            // Verify at least one navigation cell resolves cleanly via RegionAt for each of the 77 regions.
            var seenRegions = new HashSet<int>();
            var nav = map.Definition.Navigation;
            for (int y = 0; y < nav.Height && seenRegions.Count < 77; y++)
            {
                for (int x = 0; x < nav.Width && seenRegions.Count < 77; x++)
                {
                    int? reg = common.RegionMap.RegionAt(new MapGridPoint(x, y));
                    if (reg.HasValue) seenRegions.Add(reg.Value);
                }
            }
            Require(seenRegions.Count == 77,
                $"Navigation area mapping resolves all 77 regions (found {seenRegions.Count})");

            // 2. Unlock conditions: LimitLevel + all 8 AccessibleConditionIds (1205, 1206, 1207, 1208, 4003, 4065, 4066, 4445).
            var charCatalog = OfficialCharacterAssetCatalog.LoadDefault().Load();
            var lv19Res = save.ApplyInventoryTransaction("regions77-lv19", s =>
            {
                s.Player.Level = 19;
                s.Player.SubRank = 1;
                s.Player.Rank = charCatalog.RankOfSubRank(1);
                s.Player.Experience = charCatalog.CumulativeLevelExperience[19];
            });
            Require(lv19Res.IsApplied, "Set Level 19: " + lv19Res.Message);
            var lv20Unlock = common.RegionUnlocks.ReadUnlock(20);
            Require(lv20Unlock.LimitLevel == 20 && !lv20Unlock.LevelMet && !lv20Unlock.CanEnter,
                "Region 20 (LimitLevel=20) is locked at Level 19");

            var lv36Res = save.ApplyInventoryTransaction("regions77-lv36", s =>
            {
                s.Player.Level = 36;
                s.Player.SubRank = 5;
                s.Player.Rank = charCatalog.RankOfSubRank(5);
                s.Player.MaxProfessionRank = Math.Max(s.Player.MaxProfessionRank, s.Player.Rank);
                s.Player.Experience = charCatalog.CumulativeLevelExperience[36];
            });
            Require(lv36Res.IsApplied, "Set Level 36: " + lv36Res.Message);
            foreach (var cfg in configByRegion.Values.Where(c => c.LimitLevel > 0))
                Require(common.RegionUnlocks.ReadUnlock(cfg.Region).LevelMet,
                    $"Region {cfg.Region} LimitLevel={cfg.LimitLevel} met at Level 36 (actual={save.Save.Player.Level})");

            var condRegions = new (int region, int condId)[]
            {
                (2, 1205), (27, 1206), (32, 1207), (50, 1208),
            };
            foreach (var (reg, cid) in condRegions)
            {
                var st = common.RegionUnlocks.ReadUnlock(reg);
                Require(st.AccessibleConditionId == cid && !st.ConditionMet && !st.CanEnter,
                    $"Region {reg} starts locked by condition {cid}");
            }
            var storyCondRegions = configByRegion.Values
                .Where(c => c.AccessibleConditionId == 4003 || c.AccessibleConditionId == 4065
                    || c.AccessibleConditionId == 4066 || c.AccessibleConditionId == 4445)
                .ToArray();
            Require(storyCondRegions.Select(c => c.AccessibleConditionId).Distinct().Count() == 4,
                "All 4 story condition IDs (4003, 4065, 4066, 4445) present in Map11 regions");
            foreach (var cfg in storyCondRegions)
                Require(!common.RegionUnlocks.ReadUnlock(cfg.Region).ConditionMet && !common.RegionUnlocks.ReadUnlock(cfg.Region).CanEnter,
                    $"Region {cfg.Region} starts locked by story condition {cfg.AccessibleConditionId}");

            // Satisfy all 4 progress conditions (0, 25, 29, 44) and all 4 story conditions.
            var pointLimits = map.Definition.MaxRegionProgress.ToDictionary(p => p.Region, p => p.Value);
            foreach (int r in new[] { 0, 1, 5, 25, 29, 44 })
            {
                regionPoints[r] = pointLimits[r];
                Require(save.SetMapRegionProgress(11, r, 10000).Status != ProgressionResultStatus.InvalidState,
                    $"Region {r} reached 100%");
            }
            foreach (string storyKey in new[] { "SenSenThanks", "OldManAlways2", "CureWorldTree", "GriffonEndStory" })
            {
                Invoke("IncrementStoryPlayCount", storyKey);
                Invoke("CompleteStory", storyKey);
            }
            foreach (var (reg, cid) in condRegions)
                Require(common.RegionUnlocks.ReadUnlock(reg).ConditionMet,
                    $"Region {reg} unlocks after satisfying progress condition {cid}");
            foreach (var cfg in storyCondRegions)
                Require(common.RegionUnlocks.ReadUnlock(cfg.Region).ConditionMet,
                    $"Region {cfg.Region} unlocks after satisfying story condition {cfg.AccessibleConditionId}");

            // 3. Statues: regular Goddess (pid 102, Region 0) & lost Goddess (pid 202, Region 1).
            var statues = common.Statues.ReadEntities();
            Require(statues.Any(s => s.PlacementId == 102 && s.EntityClassId == 6010)
                && statues.Any(s => s.PlacementId == 202 && s.EntityClassId == 6011),
                "Common Statues module exposes both regular (6010) and lost (6011) goddesses");

            int beforeFog = regionFog.VisibleShadowCount;
            Invoke("Interact", entities[102]);
            yield return new WaitForSecondsRealtime(0.25f);
            var goddessDialog = GameObject.Find("Map11GoddessUI")?.GetComponentInChildren<GoddessTouchDialog>(true);
            Require(goddessDialog != null && goddessDialog.myTouchBtn.gameObject.activeInHierarchy,
                "Regular goddess pid 102 opens GoddessTouchDialog with active touch button at 100%");
            yield return CaptureStatueFrame("region77-goddess");
            goddessDialog.myTouchBtn.onClick.Invoke();
            yield return null;
            Invoke("CloseGoddessDialog");
            yield return null;
            Require(common.RegionMap.ReadRegions().Single(r => r.Region == 0).IsPublic,
                "Region 0 turns public after regular goddess activation");
            float fogDeadline = Time.realtimeSinceStartup + 3.5f;
            while (regionFog.VisibleShadowCount >= beforeFog && Time.realtimeSinceStartup < fogDeadline)
                yield return null;
            Require(regionFog.VisibleShadowCount < beforeFog,
                $"Activating goddess clears region fog shadow ({regionFog.VisibleShadowCount} < {beforeFog})");

            Invoke("Interact", entities[202]);
            yield return new WaitForSecondsRealtime(0.25f);
            var lostDialog = GameObject.Find("Map11GoddessUI")?.GetComponentInChildren<GoddessTouchDialog>(true);
            Require(lostDialog != null && lostDialog.myTouchBtn.gameObject.activeInHierarchy,
                "Lost goddess pid 202 opens LostGoddessTouchDialog at 100%");
            lostDialog.myTouchBtn.onClick.Invoke();
            yield return null;
            Invoke("CloseGoddessDialog");
            yield return null;
            Require(common.RegionMap.ReadRegions().Single(r => r.Region == 1).IsPublic && EntityState(202) == 1,
                "Region 1 turns public and lost goddess activation recorded");

            // 4. Mechanisms: all 21 gates + 8628 (pid 5010, Item 321) + 8629 (pid 7401, Item 322) + switch 1503 + wheel/steles.
            var gateCatalog = Resources.Load<OfficialMap11GateCatalog>("Map11/Native/gate-display-catalog");
            Require(gateCatalog != null && gateCatalog.rules?.Length == 21,
                "Gate catalog contains all 21 Map11 gate/barrier placements (13 + 8)");
            foreach (var rule in gateCatalog.rules)
            {
                Require(EntityState(rule.placementId) == 0 && !map.Movement.IsFit(new MapGridPoint(rule.gridX, rule.gridY)),
                    $"Gate {rule.placementId} ({rule.entityClassId}) starts closed and blocked");
            }

            // 8628 荆棘之门 (pid 5010, Item 321)
            Require(save.InventoryCount(321) == 0, "Starts with 0 of Item 321");
            Invoke("Interact", entities[5010]);
            yield return new WaitForSecondsRealtime(0.25f);
            var sub8628 = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockSubmitDialogView>();
            Require(sub8628 != null && !sub8628.TouchBtn.gameObject.activeInHierarchy && sub8628.LimitTipBtn.gameObject.activeInHierarchy,
                "8628 blocks unlock when Item 321 == 0");
            Invoke("CloseMap11GateDialog");
            yield return null;
            save.ApplyInventoryTransaction("regions77-grant-321", s =>
                OfflineInventoryOperations.Grant(s.Player, 321, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
            Invoke("Interact", entities[5010]);
            yield return new WaitForSecondsRealtime(0.25f);
            sub8628 = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockSubmitDialogView>();
            Require(sub8628 != null && sub8628.TouchBtn.gameObject.activeInHierarchy,
                "8628 enables unlock when Item 321 x1 owned");
            yield return CaptureStatueFrame("region77-door-8628");
            sub8628.TouchBtn.onClick.Invoke();
            yield return null;
            Require(Field<GameObject>("map11GateDialogRoot") == null && save.InventoryCount(321) == 0
                && EntityState(5010) == 1 && map.Movement.IsFit(new MapGridPoint(13, 88)),
                "8628 consumes Item 321, saves State 1, and clears blocking overlay");

            // 8629 拦路巨石 (pid 7401, Item 322)
            Require(save.InventoryCount(322) == 0, "Starts with 0 of Item 322");
            save.ApplyInventoryTransaction("regions77-grant-322", s =>
                OfflineInventoryOperations.Grant(s.Player, 322, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
            Invoke("Interact", entities[7401]);
            yield return new WaitForSecondsRealtime(0.25f);
            var sub8629 = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockSubmitDialogView>();
            Require(sub8629 != null && sub8629.TouchBtn.gameObject.activeInHierarchy,
                "8629 opens SubmitDialog with Item 322 x1 owned");
            yield return CaptureStatueFrame("region77-door-8629");
            sub8629.TouchBtn.onClick.Invoke();
            yield return null;
            Require(Field<GameObject>("map11GateDialogRoot") == null && save.InventoryCount(322) == 0
                && EntityState(7401) == 1 && map.Movement.IsFit(new MapGridPoint(142, 53)),
                "8629 consumes Item 322, saves State 1, and clears blocking overlay");

            // Puzzle stage switch (pid 1503, 6503) & wheel/steles coverage.
            Invoke("Interact", entities[1503]);
            yield return null;
            Require(EntityState(1503) == 1, "Stage switch 1503 advances to State 1");
            var mechs = common.Mechanisms.ReadEntities();
            Require(mechs.Any(m => m.PlacementId == 801) && mechs.Any(m => m.PlacementId == 5901)
                && mechs.Any(m => m.PlacementId == 3802) && mechs.Any(m => m.PlacementId == 4003),
                "Common Mechanisms module includes 6019 wheels and 6560/6563 steles");

            // 5. Ores (pid 115, 8011) & Gatherables (pid 120 -> 8101 青禾, pid 604 -> 40500 风铃草).
            var ores = common.Ores.ReadEntities();
            var plants = common.Gatherables.ReadEntities();
            Require(ores.Count > 0 && plants.Count > 0, "Map11 exposes ores and gatherables");
            save.ApplyInventoryTransaction("regions77-stamina-and-food", s =>
            {
                OfflineInventoryOperations.Grant(s.Player, 57, 100, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                OfflineInventoryOperations.Grant(s.Player, 115, 50, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            });
            long staminaBefore = save.InventoryCount(57);
            Invoke("Interact", entities[115]);
            yield return null;
            Require(save.InventoryCount(57) < staminaBefore,
                "Ore pid 115 (8011) consumes stamina and settles ore mining");

            long wheatBefore = save.InventoryCount(8101);
            Invoke("Interact", entities[120]);
            yield return null;
            Require(save.InventoryCount(8101) > wheatBefore,
                $"Gatherable pid 120 grants 青禾 (8101): {wheatBefore} -> {save.InventoryCount(8101)}");

            Require(save.RecordGoddessActivated(11, 5, "regions77-goddess-5").Status != ProgressionResultStatus.InvalidState,
                "Region 5 marked public for breakthrough material gatherable");
            long bellBefore = save.InventoryCount(40500);
            Invoke("Interact", entities[604]);
            yield return null;
            Require(save.InventoryCount(40500) > bellBefore,
                $"Gatherable pid 604 grants 风铃草 (40500): {bellBefore} -> {save.InventoryCount(40500)}");

            // 6. Destiny Exploration: verify all 17 main regions + execute 1x explore.
            var mainExploreRegions = new[] { 0, 2, 6, 8, 12, 15, 20, 25, 27, 29, 32, 38, 42, 44, 50, 52, 54 };
            var interJson = OfficialEquipmentJson.Parse(Resources.Load<TextAsset>("World/Mainline/interactions").text, true) as Dictionary<string, object>;
            var interM11 = ((List<object>)interJson["regions"]).Cast<Dictionary<string, object>>()
                .Where(r => Convert.ToInt32(r["MapClassId"]) == 11)
                .ToDictionary(r => Convert.ToInt32(r["Region"]));
            foreach (int r in mainExploreRegions)
            {
                var row = interM11[r];
                Require(!Convert.ToBoolean(row["ForbidExplore"]) && ((List<object>)row["DropItems"]).Count == 3,
                    $"Main region {r} supports destiny exploration with 3 DropItems");
            }
            Require(!common.DestinyExploration.ReadState().CanExplore,
                "DestinyExploration stays locked before acquiring compass item 4016");
            save.ApplyInventoryTransaction("regions77-explore-key-4016", s =>
                OfflineInventoryOperations.Grant(s.Player, 4016, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
            int exploreTotalBefore = save.Save.World.Exploration.TotalCount;
            Require(common.DestinyExploration.TryOpenConfirmation(1),
                "DestinyExploration opens ExploreConfirmDialog after unlocking 4016");
            yield return new WaitForSecondsRealtime(0.5f);
            var confirmDialog = GameObject.Find("ExploreConfirmDialog");
            Require(confirmDialog != null, "ExploreConfirmDialog mounted");
            yield return CaptureStatueFrame("region77-explore");
            var confirmBtn = confirmDialog.GetComponentsInChildren<Button>(true)
                .FirstOrDefault(b => b.gameObject.name.IndexOf("Confirm", StringComparison.OrdinalIgnoreCase) >= 0);
            Require(confirmBtn != null, "ExploreConfirmDialog has Confirm button");
            confirmBtn.onClick.Invoke();
            yield return new WaitForSecondsRealtime(0.4f);
            Require(save.Save.World.Exploration.TotalCount == exploreTotalBefore + 1,
                "Destiny exploration increments TotalCount and spawns exploration result");

            // 7. Cold-load persistence check.
            long wheatSaved = save.InventoryCount(8101);
            long bellSaved = save.InventoryCount(40500);
            int exploreSaved = save.Save.World.Exploration.TotalCount;
            Invoke("SaveLocalProgress");
            UnityEngine.Object.Destroy(runtime.gameObject);
            yield return null;
            OpenMap(canvas);
            deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Cold-loaded Map11 runtime ready");

            save = Field<OfflineMainlineProgressSession>("progressionSave");
            map = Field<OfficialWorldMapSession>("session");
            entities = Field<IDictionary>("mapEntities");
            common = runtime.CommonModules;
            Require(common.RegionMap.ReadRegions().Count == 77, "Cold-load preserves all 77 regions");
            Require(common.RegionMap.ReadRegions().Single(r => r.Region == 0).IsPublic
                && common.RegionMap.ReadRegions().Single(r => r.Region == 1).IsPublic,
                "Cold-load preserves public state of Region 0 and Region 1");
            Require(EntityState(5010) == 1 && map.Movement.IsFit(new MapGridPoint(13, 88)),
                "Cold-load preserves 8628 door State 1 and passable ground");
            Require(EntityState(7401) == 1 && map.Movement.IsFit(new MapGridPoint(142, 53)),
                "Cold-load preserves 8629 door State 1 and passable ground");
            Require(EntityState(1503) == 1, "Cold-load preserves stage switch 1503 State 1");
            Require(save.InventoryCount(321) == 0 && save.InventoryCount(322) == 0
                && save.InventoryCount(8101) == wheatSaved && save.InventoryCount(40500) == bellSaved
                && save.Save.World.Exploration.TotalCount == exploreSaved,
                "Cold-load preserves inventory and exploration TotalCount");
            yield return CaptureStatueFrame("region77-cold-loaded");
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
