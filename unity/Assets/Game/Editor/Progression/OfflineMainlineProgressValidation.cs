using System;
using System.IO;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;
using UnityEditor;
using UnityEngine;

namespace Zjcs.Editor.Progression
{
    public static class OfflineMainlineProgressValidation
    {
        [MenuItem("Zjcs/Validate/Offline Mainline Progress")]
        public static void Run()
        {
            OfficialMainlineTaskCatalog catalog = OfficialMainlineTaskCatalog.LoadDefault();
            string validationRoot = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            if (string.IsNullOrWhiteSpace(validationRoot) || !Directory.Exists(validationRoot))
                throw new InvalidOperationException("ZJCS_VALIDATION_DIR must name this validation session.");
            string root = Path.Combine(validationRoot, "mainline-" + Guid.NewGuid().ToString("N"));
            try
            {
                var slots = new ProfileSlotCatalog(root);
                ValidateTaskStates(slots, catalog);
                string slot = slots.CreateSlot();
                string fantasyTowerSavePath = Path.Combine(slots.GetSlotDirectory(slot), "fantasy-tower-save.json");
                Func<int, int> readDemonBattleLayer = entryIndex =>
                    OfflineFantasyTowerSession.ReadClearedLayer(fantasyTowerSavePath, entryIndex);
                long slotCreatedAt = slots.GetCreatedAtUnixSeconds(slot);
                Require(slotCreatedAt > 0, "Persist the local profile creation time");
                OfflineMainlineProgressSession session = OfflineMainlineProgressSession.Open(
                    slots, slot, catalog, readDemonBattleLayer);
                Require(session.Save.CreatedAtUnixSeconds == slotCreatedAt,
                    "Copy the profile creation time into its progress save");
                Require(session.GetCurrentTask(out var initialTask, out bool initialReady).Status
                        == ProgressionResultStatus.NotReady && initialTask.classId == 1000 && !initialReady
                    && session.GetTaskProgress(initialTask.finishCondition, out long initialCurrent,
                        out long initialTarget).Status == ProgressionResultStatus.Ready
                    && initialCurrent == 0 && initialTarget == 2 && session.Save.World.Maps.Count == 0
                    && session.ClaimTask(1000).Status == ProgressionResultStatus.NotReady,
                    "Show the original zero battle count before entering a map, without granting a reward");
                Require(catalog.TryGetTask(1005, out var unvisitedTask)
                    && session.GetTaskProgress(unvisitedTask.finishCondition, out long unvisitedCurrent,
                        out long unvisitedTarget).Status == ProgressionResultStatus.Ready
                    && unvisitedCurrent == 0 && unvisitedTarget == 10000 && session.Save.World.Maps.Count == 0,
                    "Read original zero exploration progress without creating a map record");
                Require(catalog.TryGetTask(1030, out var professionTask)
                    && session.GetTaskProgress(professionTask.finishCondition, out long professionCurrent,
                        out long professionTarget).Status == ProgressionResultStatus.Ready
                    && professionCurrent == 0 && professionTarget == 1,
                    "The confirmed local profession-rank source supports the locked initial rank");
                OfficialMainlineMapProfile dragonProfile = OfficialMainlineMapProfile.Get(14);
                Require(dragonProfile.RegionCount == 111 && dragonProfile.DefaultEntryPlacementId == 101
                    && dragonProfile.RequiredAccessConditions.Count == 16 && dragonProfile.IsRuntimeEntryReady
                    && dragonProfile.EntityPrefabCatalogResource == "Map14/Native/entity-prefab-catalog"
                    && !string.IsNullOrEmpty(dragonProfile.EntityPrefabManifest),
                    "Register Dragon Country source metadata and the connected native-world entry");
                OfficialMainlineMapProfile mountainProfile = OfficialMainlineMapProfile.Get(12);
                Require(mountainProfile.RegionShadowCount == 98 && mountainProfile.RegionCount == 99
                    && mountainProfile.DefaultEntryPlacementId == 101 && mountainProfile.IsRuntimeEntryReady,
                    "Register Mountain Country source regions and the original default entry");
                session.Save.Player.UnlockedMapClassIds.Add(14);
                session.Save.Player.UnlockedMapClassIds.Add(13);
                Require(OfficialMainlineMapRuntime.ResolveHomeReturnMap(session.Save) == 14,
                    "Route home to the unlocked Map14 native-world entry");
                session.Save.Player.UnlockedMapClassIds.Remove(14);
                Require(OfficialMainlineMapRuntime.ResolveHomeReturnMap(session.Save) == 13,
                    "Fall back to the next unlocked map when Map14 is not unlocked");
                session.Save.Player.UnlockedMapClassIds.Remove(13);
                session.Save.Player.UnlockedMapClassIds.Add(12);
                Require(OfficialMainlineMapRuntime.ResolveHomeReturnMap(session.Save) == 12,
                    "Route home to the highest unlocked map whose runtime entry is ready");
                session.Save.Player.UnlockedMapClassIds.Remove(12);
                foreach (int mapId in new[] { 12, 13, 15 })
                {
                    var profile = OfficialMainlineMapProfile.Get(mapId);
                    Require(profile.GetEntryLockMessage(session.Save) != null && !profile.CanReturnFromHome(session.Save),
                        "A locked progression map must be unavailable through both entry paths: " + mapId);
                    session.Save.Player.UnlockedMapClassIds.Add(mapId);
                    Require(profile.GetEntryLockMessage(session.Save) == null && profile.CanReturnFromHome(session.Save),
                        "A recorded progression unlock must open both entry paths: " + mapId);
                    session.Save.Player.UnlockedMapClassIds.Remove(mapId);
                }
                Require(dragonProfile.GetEntryLockMessage(session.Save) == null && !dragonProfile.CanReturnFromHome(session.Save),
                    "Map14's explicit entry is available before its unlock is recorded for home return");
                Require(session.InitializeMap(10, new[] { 0, 1, 2, 3, 4 }).IsApplied,
                    "Initialize the five official Map10 regions");
                string activationSlot = slots.CreateSlot();
                OfflineMainlineProgressSession activation = OfflineMainlineProgressSession.Open(
                    slots, activationSlot, catalog, readDemonBattleLayer);
                Require(!activation.Save.Player.UnlockedMapClassIds.Contains(13),
                    "Keep Map13 closed before its official Map12 activation result");
                Require(activation.ApplyMapActivationResult(13, false, "map12:8101:activate:loss").Status
                    == ProgressionResultStatus.NotReady
                    && !activation.Save.Player.UnlockedMapClassIds.Contains(13),
                    "Do not activate Map13 after a lost Map12 result");
                Require(activation.ApplyMapActivationResult(13, true, "map12:8101:activate:stage-win").IsApplied
                    && activation.Save.Player.UnlockedMapClassIds.Contains(13),
                    "Activate Map13 from the confirmed Map12 result component target");
                Require(activation.ApplyMapActivationResult(13, true, "map12:8101:activate:stage-win").Status
                    == ProgressionResultStatus.Unchanged,
                    "Ignore a replayed Map13 activation result receipt");
                OfflineMainlineProgressSession activationRestored = OfflineMainlineProgressSession.Open(
                    slots, activationSlot, catalog, readDemonBattleLayer);
                Require(activationRestored.Save.Player.UnlockedMapClassIds.Contains(13),
                    "Restore Map13 activation from the local profile save");
                long goldReachedAt = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                Require(activation.StartMap15Preparation(goldReachedAt).Status == ProgressionResultStatus.NotReady,
                    "Do not allow the Map15 manual countdown before rank 5");
                Require(activation.ApplyCharacterMutation(player =>
                {
                    player.Rank = 5;
                    player.RankUnlockTimes.Add(new OfflineRankUnlockTime { Rank = 5, UnixSeconds = goldReachedAt });
                }, "rank-up-to-gold").IsApplied,
                    "Persist rank 5 without implicitly starting the Map15 countdown");
                var prepareCondition = new OfficialTaskCondition { type = "MapWorldActivedCondition", mapClassId = 15 };
                Require(activation.WorldAloneStatus(15) == 0
                    && activation.GetTaskProgress(prepareCondition, out long prepareCurrent, out long prepareTarget).Status
                        == ProgressionResultStatus.Ready && prepareCurrent == 0 && prepareTarget == 1
                    && activation.RefreshMap15Preparation(goldReachedAt + 14L * 24 * 60 * 60 - 1).Status
                        == ProgressionResultStatus.Unchanged,
                    "Do not create or start Map15 preparation automatically after rank 5");
                Require(activation.MarkWorldAloneAppeared(15, goldReachedAt,
                        "map14:story:appear-map15").IsApplied
                    && activation.WorldAloneStatus(15) == 0
                    && activation.RefreshMap15Preparation(goldReachedAt + 14L * 24 * 60 * 60 - 1).Status
                        == ProgressionResultStatus.Unchanged,
                    "An appearance record alone does not start the manually initiated countdown");
                long preparationStartedAt = goldReachedAt + 3L * 24 * 60 * 60;
                Require(activation.StartMap15Preparation(preparationStartedAt).IsApplied
                    && activation.StartMap15Preparation(preparationStartedAt + 1).Status == ProgressionResultStatus.Unchanged
                    && activation.GetMap15PreparationState(preparationStartedAt).RemainingSeconds == 14L * 24 * 60 * 60,
                    "Start one persistent 14-day countdown from the user's manual action");
                Require(activation.RefreshMap15Preparation(preparationStartedAt + 14L * 24 * 60 * 60 - 1).Status
                    == ProgressionResultStatus.Unchanged,
                    "Keep Map15 closed until the manually started 14-day boundary");
                Require(activation.GetMap15PreparationState(preparationStartedAt + 14L * 24 * 60 * 60).Unlocked
                    && activation.WorldAloneStatus(15) == 1
                    && activation.GetTaskProgress(prepareCondition, out prepareCurrent, out prepareTarget).Status
                        == ProgressionResultStatus.Ready && prepareCurrent == 1 && prepareTarget == 1,
                    "Persist PrepareEnd exactly 14 days after the manual countdown starts");
                Require(activation.MarkWorldAloneAppeared(15, goldReachedAt,
                        "map14:story:appear-map15").Status == ProgressionResultStatus.Unchanged,
                    "Ignore a replayed independent-world appearance event");
                OfflineMainlineProgressSession preparationRestored = OfflineMainlineProgressSession.Open(
                    slots, activationSlot, catalog, readDemonBattleLayer);
                Require(preparationRestored.WorldAloneStatus(15) == 1
                    && preparationRestored.GetMap15PreparationState(preparationStartedAt).CountdownStarted
                    && preparationRestored.GetMap15PreparationState(preparationStartedAt).Unlocked,
                    "Restore the Map15 countdown and unlocked state after reopening the profile");
                string map16RankFourSlot = slots.CreateSlot();
                OfflineMainlineProgressSession map16RankFour = OfflineMainlineProgressSession.Open(
                    slots, map16RankFourSlot, catalog, readDemonBattleLayer);
                long rankFourReachedAt = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                Require(map16RankFour.ApplyCharacterMutation(player =>
                {
                    player.Rank = 4;
                    player.RankUnlockTimes.Add(new OfflineRankUnlockTime
                    {
                        Rank = 4,
                        UnixSeconds = rankFourReachedAt
                    });
                }, "map16-rank-four").IsApplied,
                    "Persist the first local Silver rank timestamp for Map16 preparation");
                long map16PreparationStartedAt = rankFourReachedAt + 7L * 24 * 60 * 60;
                long map16RankFourUnlockAt = rankFourReachedAt + 14L * 24 * 60 * 60;
                Require(map16RankFour.StartMap16Preparation(map16PreparationStartedAt).IsApplied
                    && map16RankFour.GetMap16PreparationState(map16RankFourUnlockAt - 1).UnlockAtUnixSeconds
                        == map16RankFourUnlockAt
                    && map16RankFour.RefreshMap16Preparation(map16RankFourUnlockAt - 1).Status
                        == ProgressionResultStatus.Unchanged
                    && map16RankFour.RefreshMap16Preparation(map16RankFourUnlockAt).IsApplied
                    && map16RankFour.GetMap16PreparationState(map16RankFourUnlockAt).Unlocked,
                    "Require 14 days after first Silver rank and unlock exactly at the boundary");

                string map16MinimumSlot = slots.CreateSlot();
                OfflineMainlineProgressSession map16Minimum = OfflineMainlineProgressSession.Open(
                    slots, map16MinimumSlot, catalog, readDemonBattleLayer);
                long map16MinimumStart = rankFourReachedAt + 30L * 24 * 60 * 60;
                Require(map16Minimum.ApplyCharacterMutation(player =>
                {
                    player.Rank = 4;
                    player.RankUnlockTimes.Add(new OfflineRankUnlockTime
                    {
                        Rank = 4,
                        UnixSeconds = rankFourReachedAt
                    });
                }, "map16-rank-four-minimum").IsApplied
                    && map16Minimum.StartMap16Preparation(map16MinimumStart).IsApplied
                    && map16Minimum.GetMap16PreparationState(map16MinimumStart).UnlockAtUnixSeconds
                        == map16MinimumStart + 300
                    && map16Minimum.RefreshMap16Preparation(map16MinimumStart + 299).Status
                        == ProgressionResultStatus.Unchanged
                    && map16Minimum.RefreshMap16Preparation(map16MinimumStart + 300).IsApplied,
                    "Keep the 300-second minimum when the Silver-rank delay has already elapsed");

                string map16HigherRankSlot = slots.CreateSlot();
                OfflineMainlineProgressSession map16HigherRank = OfflineMainlineProgressSession.Open(
                    slots, map16HigherRankSlot, catalog, readDemonBattleLayer);
                Require(map16HigherRank.ApplyCharacterMutation(player => player.Rank = 5,
                        "map16-rank-five").IsApplied
                    && map16HigherRank.StartMap16Preparation(map16MinimumStart).IsApplied
                    && map16HigherRank.GetMap16PreparationState(map16MinimumStart).UnlockAtUnixSeconds
                        == map16MinimumStart + 300
                    && map16HigherRank.RefreshMap16Preparation(map16MinimumStart + 299).Status
                        == ProgressionResultStatus.Unchanged
                    && map16HigherRank.RefreshMap16Preparation(map16MinimumStart + 300).IsApplied,
                    "Skip the 14-day delay above Silver while retaining the 300-second minimum");
                Require(OfficialMainlineMapRuntime.ResolveHomeReturnMap(session.Save) == 10,
                    "Keep Map11 closed until Map10 task 1040 is claimed");
                var forestProfile = OfficialMainlineMapProfile.Get(11);
                session.Save.Player.UnlockedMapClassIds.Add(11);
                Require(forestProfile.GetEntryLockMessage(session.Save) != null && !forestProfile.CanReturnFromHome(session.Save),
                    "A standalone map unlock flag cannot substitute for the claimed Map11 task");
                session.Save.Player.UnlockedMapClassIds.Remove(11);
                session.Save.Tasks.ClaimedMainlineTaskIds.Add(1040);
                Require(OfficialMainlineMapRuntime.ResolveHomeReturnMap(session.Save) == 11
                    && forestProfile.GetEntryLockMessage(session.Save) == null,
                    "Open Map11 after Map10 task 1040 is claimed");
                session.Save.Tasks.ClaimedMainlineTaskIds.Remove(1040);

                Require(session.RecordMapBattle(10, 0, 1, "map10-battle-1").IsApplied,
                    "Record the first actual victory");
                Require(session.RecordMapBattle(10, 0, 1, "map10-battle-1").Status == ProgressionResultStatus.Unchanged,
                    "Ignore a replayed battle receipt");
                Require(session.RecordMapBattle(10, 0, 1, "map10-battle-2").IsApplied,
                    "Record the second actual victory");
                ProgressionResult firstTaskResult = session.GetCurrentTask(
                    out OfficialMainlineTaskDefinition task, out bool ready);
                Require(firstTaskResult.Status == ProgressionResultStatus.Ready
                    && task.classId == 1000 && ready,
                    "Unlock original mainline task 1000 from two region 0 wins (status="
                    + firstTaskResult.Status + ", task=" + (task == null ? 0 : task.classId)
                    + ", candidate=" + firstTaskResult.TaskClassId + ", ready=" + ready
                    + ", unsupported=" + firstTaskResult.UnsupportedCondition + ")");
                Require(session.RecordMapBattle(10, 0, 1, "map10-battle-3").IsApplied
                    && session.GetTaskProgress(task.finishCondition, out long battleCurrent,
                        out long battleTarget).Status == ProgressionResultStatus.Ready
                    && battleCurrent == 3 && battleTarget == 2,
                    "Preserve the original raw condition progress above its target; description formatting owns clamping");
                Require(session.ClaimTask(1000).IsApplied && session.InventoryCount(2) == 30,
                    "Claim task 1000 and persist its original 30 item 2 reward");

                Require(session.SetMapRegionProgress(10, 0, 10000).IsApplied,
                    "Record the official completed region 0 progress");
                Require(session.GetCurrentTask(out task, out ready).Status == ProgressionResultStatus.Ready
                    && task.classId == 1005 && ready,
                    "Unlock task 1005 from the saved region progress and task receipt");
                Require(session.ClaimTask(1005).IsApplied && session.InventoryCount(2) == 60,
                    "Claim task 1005 and persist its original reward");

                OfflineMainlineProgressSession restored = OfflineMainlineProgressSession.Open(
                    slots, slot, catalog, readDemonBattleLayer);
                Require(restored.Save.Tasks.ClaimedMainlineTaskIds.Contains(1000)
                    && restored.Save.Tasks.ClaimedMainlineTaskIds.Contains(1005)
                    && restored.InventoryCount(2) == 60,
                    "Restore task receipts and reward inventory from the profile save");
                Require(restored.GetCurrentTask(out task, out ready).Status == ProgressionResultStatus.NotReady
                    && task.classId == 1010 && !ready,
                    "Expose the next task only after its own region progress condition");

                Require(catalog.OrderedTasks.Count(value => value.classId >= 1045
                    && value.classId <= 1160 && value.classId % 5 == 0) == 24,
                    "Load all 24 fixed-version Map11 mainline tasks");
                Require(catalog.TryGetTask(1070, out OfficialMainlineTaskDefinition demonTask),
                    "Load Map11 demon battlefield task 1070");
                restored.Save.Tasks.ClaimedMainlineTaskIds.Add(1065);
                OfflineFantasyTowerSession tower = OfflineFantasyTowerSession.Open(slots, slot);
                Require(tower.SetClearedLayer(1, 1) == FantasyTowerResult.Applied,
                    "Persist the first cleared demon battlefield layer");
                ProgressionResult towerProgress = restored.GetTaskProgress(demonTask.finishCondition,
                    out long towerCurrent, out long towerTarget);
                Require(towerProgress.Status == ProgressionResultStatus.Ready
                    && towerCurrent == 2 && towerTarget == 3
                    && restored.ClaimTask(1070).Status == ProgressionResultStatus.NotReady,
                    "Match official layer-plus-one display and reject a premature task claim");
                FantasyTowerResult secondLayer = tower.SetClearedLayer(1, 2);
                ProgressionResult demonTaskClaim = restored.ClaimTask(1070);
                Require(secondLayer == FantasyTowerResult.Applied && demonTaskClaim.IsApplied
                    && restored.InventoryCount(2) == 90 && restored.Save.Player.Experience == 50,
                    "Claim task 1070 after clearing its configured layer and grant fixed rewards (layer="
                    + secondLayer + ", claim=" + demonTaskClaim.Status + ", unsupported="
                    + demonTaskClaim.UnsupportedCondition + ", message=" + demonTaskClaim.Message
                    + ", cleared=" + readDemonBattleLayer(1) + ", item2=" + restored.InventoryCount(2)
                    + ", experience=" + restored.Save.Player.Experience + ")");
                OfflineMainlineProgressSession towerRestored = OfflineMainlineProgressSession.Open(
                    slots, slot, catalog, readDemonBattleLayer);
                Require(towerRestored.Save.Tasks.ClaimedMainlineTaskIds.Contains(1070)
                    && towerRestored.InventoryCount(2) == 90 && towerRestored.Save.Player.Experience == 50,
                    "Restore Map11 task claim and rewards from the local save");

                Require(restored.InitializeMap(11, new[] { 0 }).IsApplied,
                    "Initialize a second map for the shared witch activation count");
                Require(restored.RecordWitchActivated(10, 9001, "witch-map10-9001").IsApplied
                    && restored.ActiveWitchCount == 1,
                    "Count the first activated witch from Map10");
                Require(restored.RecordWitchActivated(11, 11001, "witch-map11-11001").IsApplied
                    && restored.ActiveWitchCount == 2,
                    "Accumulate activated witches across maps");
                Require(restored.RecordWitchActivated(11, 11001, "witch-map11-11001-replay").Status
                    == ProgressionResultStatus.Unchanged && restored.ActiveWitchCount == 2,
                    "Do not count a previously activated witch twice");
                OfflineMainlineProgressSession witchRestored = OfflineMainlineProgressSession.Open(
                    slots, slot, catalog, readDemonBattleLayer);
                Require(witchRestored.ActiveWitchCount == 2,
                    "Restore the global activated witch count from the profile save");

                Require(witchRestored.ApplyStatueVisit("20261025", "witch", 11, 2801, "witch-daily-1",
                    -1f, new[] { 28500 }, new[] { new OfflineItemStack { ItemId = 110, Count = 2 } }, 100).IsApplied,
                    "Commit a witch visit, item reward and next-battle effects atomically");
                Require(witchRestored.ApplyStatueVisit("20261025", "hero", 10, 9002, "hero-daily-1",
                    0f, new[] { 28501 }, Array.Empty<OfflineItemStack>(), 100).Status == ProgressionResultStatus.NotReady,
                    "A witch visit consumes the shared daily hero and witch quota");
                var statueRestored = OfflineMainlineProgressSession.Open(slots, slot, catalog, readDemonBattleLayer);
                Require(statueRestored.HasVisitedStatueOn("20261025")
                    && statueRestored.Save.Player.PendingStatueBattleEffects.Count == 1
                    && statueRestored.Save.Player.PendingStatueBattleEffects[0].HpPercentChange == -1f
                    && statueRestored.Save.Player.PendingStatueBattleEffects[0].StatusEffectClassIds.SequenceEqual(new[] { 28500 })
                    && statueRestored.InventoryCount(110) == 2,
                    "Quit and reload retain the daily quota, item reward and unapplied battle effects");
                Require(statueRestored.ApplyStatueVisit("20261025", "witch", 11, 2801, "witch-daily-1",
                    -1f, new[] { 28500 }, new[] { new OfflineItemStack { ItemId = 110, Count = 2 } }, 100).Status
                    == ProgressionResultStatus.Unchanged && statueRestored.InventoryCount(110) == 2,
                    "Replayed statue receipts cannot grant rewards twice");
                Require(statueRestored.ClearPendingStatueBattleEffects("battle-end-1").IsApplied
                    && statueRestored.HasVisitedStatueOn("20261025")
                    && statueRestored.Save.Player.PendingStatueBattleEffects.Count == 0,
                    "Battle end clears effects while keeping the shared daily quota");
                Require(statueRestored.ApplyStatueVisit("20261026", "hero", 10, 9002, "hero-daily-2",
                    0f, new[] { 28501 }, Array.Empty<OfflineItemStack>(), 100).IsApplied,
                    "A new day permits another shared statue visit");

                Require(restored.ApplyInventoryTransaction("inventory-units", save =>
                {
                    Require(OfflineInventoryOperations.Grant(save.Player, 140, 1, 100, 200, true).IsApplied,
                        "Track the first timed item unit");
                    Require(OfflineInventoryOperations.Grant(save.Player, 140, 1, 150, 300, true).IsApplied,
                        "Track the second timed item unit");
                    save.Player.InventoryRandomState = 42;
                }).IsApplied, "Commit item units and random state together");
                Require(restored.ApplyInventoryTransaction("inventory-units", save =>
                    save.Player.InventoryRandomState = 99).Status == ProgressionResultStatus.Unchanged
                    && restored.Save.Player.InventoryRandomState == 42,
                    "Ignore a replayed inventory transaction without advancing random state");
                Require(restored.ApplyInventoryTransaction("inventory-boundary", save =>
                    Require(OfflineInventoryOperations.ExpiredCount(save.Player.Inventory
                        .Single(value => value.ItemId == 140), 200) == 0,
                        "Keep a timed item valid at its exact expiry timestamp")).IsApplied,
                    "Use the original strict-greater-than expiry boundary");
                Require(restored.ApplyInventoryTransaction("inventory-expire", save =>
                    Require(OfflineInventoryOperations.RemoveExpired(save.Player, 140, 201) == 1,
                        "Remove only the earliest expired unit")).IsApplied
                    && restored.InventoryCount(140) == 1,
                    "Persist timed unit expiry without removing later units");
                ProgressionResult rollback = restored.ApplyInventoryTransaction("inventory-rollback", save =>
                {
                    save.Player.InventoryRandomState = 100;
                    throw new InvalidOperationException("cancel");
                });
                Require(rollback.Status == ProgressionResultStatus.InvalidState
                    && restored.Save.Player.InventoryRandomState == 42,
                    "Roll back cancelled item and random mutations");

                Require(restored.ApplyInventoryTransaction("hand-in-seed", save =>
                    Require(OfflineInventoryOperations.Grant(save.Player, 2208, 1, 100).IsApplied,
                        "Seed the configured official hand-in item")).IsApplied,
                    "Persist hand-in inventory before submission");
                var handInItems = new System.Collections.Generic.Dictionary<int, long> { [2208] = 1 };
                Require(restored.CanHandInItem(4, 1)
                    && restored.SubmitHandInItem(4, 1, handInItems, 100, "map14:hand-in:4:1").IsApplied
                    && restored.InventoryCount(2208) == 0 && restored.HandInItemCount(4) == 1,
                    "Consume the configured item and advance its submission count atomically");
                Require(restored.SubmitHandInItem(4, 1, handInItems, 100, "map14:hand-in:4:1").Status
                    == ProgressionResultStatus.Unchanged,
                    "Ignore a replayed hand-in receipt after reaching its maximum");
                Require(restored.SubmitHandInItem(4, 1, handInItems, 100, "map14:hand-in:4:2").Status
                    == ProgressionResultStatus.InvalidState,
                    "Reject submissions beyond the configured maximum");
                OfflineMainlineProgressSession handInRestored = OfflineMainlineProgressSession.Open(
                    slots, slot, catalog, readDemonBattleLayer);
                Require(handInRestored.HandInItemCount(4) == 1 && !handInRestored.CanHandInItem(4, 1)
                    && handInRestored.InventoryCount(2208) == 0,
                    "Restore hand-in count and consumed inventory from the profile save");

                Debug.Log("Offline mainline progress validation passed: tasks, rewards, statue transactions, hand-in transactions and save reload.");
            }
            finally
            {
                if (Directory.Exists(root)) Directory.Delete(root, true);
            }
        }

        private static void ValidateTaskStates(ProfileSlotCatalog slots, OfficialMainlineTaskCatalog catalog)
        {
            string slot = slots.CreateSlot();
            var session = OfflineMainlineProgressSession.Open(slots, slot, catalog);
            foreach (var task in catalog.OrderedTasks)
                Require(session.GetMainlineTaskState(task.classId, out var state).Status == ProgressionResultStatus.Ready
                    && state == (task.classId == 1000 ? OfflineMainlineTaskState.Processing : OfflineMainlineTaskState.Unavailable),
                    "Resolve the full 55-task acquisition chain before its first completion");
            Require(session.InitializeMap(10, new[] { 0, 1, 2, 3, 4 }).IsApplied
                && session.RecordMapBattle(10, 0, 1, "task-state-battle-1").IsApplied
                && session.RecordMapBattle(10, 0, 1, "task-state-battle-2").IsApplied
                && session.SetMapRegionProgress(10, 0, 10000).IsApplied,
                "Commit real source progress before resolving Completed tasks");
            string before = File.ReadAllText(slots.GetProgressPath(slot));
            var complete = new OfficialTaskCondition { type = "TaskCompleteCondition", taskClassIds = new[] { 1000, 1005 } };
            var submitted = new OfficialTaskCondition { type = "TaskSubmitCondition", taskClassIds = new[] { 1000, 1005 } };
            Require(session.GetTaskProgress(complete, out long completeCurrent, out long completeTarget).Status
                    == ProgressionResultStatus.Ready && completeCurrent == 2 && completeTarget == 2
                && session.GetTaskProgress(submitted, out long submitCurrent, out long submitTarget).Status
                    == ProgressionResultStatus.Ready && submitCurrent == 0 && submitTarget == 2
                && session.GetMainlineTaskState(1005, out var hidden).Status == ProgressionResultStatus.Ready
                    && hidden == OfflineMainlineTaskState.Completed
                && session.GetMainlineTaskState(1010, out var acquired).Status == ProgressionResultStatus.Ready
                    && acquired == OfflineMainlineTaskState.Processing,
                "Acquisition counts unclaimed Completed tasks while Display alone waits for submission");
            Require(session.InventoryCount(2) == 0 && File.ReadAllText(slots.GetProgressPath(slot)) == before,
                "Task-state queries never award items or write the profile");
            session = OfflineMainlineProgressSession.Open(slots, slot, catalog);
            Require(session.GetMainlineTaskState(1005, out hidden).Status == ProgressionResultStatus.Ready
                && hidden == OfflineMainlineTaskState.Completed && File.ReadAllText(slots.GetProgressPath(slot)) == before,
                "Restore Completed from saved source progress before any reward submission");
            Require(session.ClaimTask(1005).IsApplied && session.InventoryCount(2) == 30
                && session.GetTaskProgress(complete, out completeCurrent, out completeTarget).Status == ProgressionResultStatus.Ready
                    && completeCurrent == 2
                && session.GetTaskProgress(submitted, out submitCurrent, out submitTarget).Status == ProgressionResultStatus.Ready
                    && submitCurrent == 1
                && session.GetMainlineTaskState(1005, out var received).Status == ProgressionResultStatus.Ready
                    && received == OfflineMainlineTaskState.Received,
                "Display is not a submission gate; a received task is counted once and awards once");
            Require(session.ClaimTask(1000).IsApplied && session.InventoryCount(2) == 60
                && session.ClaimTask(1005).Status == ProgressionResultStatus.Unchanged,
                "Keep independent completed-task submissions atomic and replay-safe");
            session = OfflineMainlineProgressSession.Open(slots, slot, catalog);
            Require(session.GetTaskProgress(submitted, out submitCurrent, out submitTarget).Status == ProgressionResultStatus.Ready
                && submitCurrent == 2 && session.InventoryCount(2) == 60,
                "Restore submitted IDs, their counts and fixed rewards together");
        }

        private static void Require(bool condition, string step)
        {
            if (!condition) throw new InvalidOperationException("Offline mainline validation failed: " + step);
        }
    }
}
