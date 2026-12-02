using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using R = Zjcs.Official.AchievementRules.OfficialAchievementRewardRecord;

namespace Zjcs.Validation.TreasureGifts
{
    public static class TreasureGiftsValidation
    {
        static int checks;
        static void Check(bool value, string message) { checks++; if (!value) throw new InvalidOperationException(message); }
        public static void Run()
        {
            try {
                string work = Environment.GetEnvironmentVariable("ZJCS_TREASURE_GIFTS_OUTPUT");
                if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json")))
                    throw new InvalidOperationException("Use an owned isolated validation workspace.");
                var catalog = OfflineTreasureGiftCatalog.LoadDefault(); var rules = OfflineTreasureCatalog.Load();
                foreach (int group in catalog.Groups(15).Concat(catalog.Groups(71))) {
                    Check(catalog.MaximumCompletedIndex(group, -1) == -1, "unearned group has no reward index");
                    foreach (int position in new[] { 0, 1, 19, 20, 21, catalog.Count(group) / 2, catalog.Count(group) - 1 }.Distinct().Where(i => i >= 0 && i < catalog.Count(group))) {
                        var entry = catalog.Get(group, position); int max = catalog.MaximumCompletedIndex(group, entry.Target);
                        Check(max >= position && catalog.Get(group, max).Target <= entry.Target
                            && (max + 1 == catalog.Count(group) || catalog.Get(group, max + 1).Target > entry.Target),
                            "original single/cyclic threshold resolves its last completed index");
                        Check(catalog.MaximumCompletedIndex(group, entry.Target - 1) < position, "exact generated threshold has no early reward");
                    }
                }
                var diagnostics = new List<string>(); var record = new R(diagnostics.Add) { CanRewardsMaxIndex = 2 };
                Check(!record.TryAddGotRewardByIndex(1, 1) && diagnostics.Count == 1 && record.GotRewardMaxIndex == -1,
                    "original shared record rejects a skipped sequential index");
                Check(record.TryAddGotRewardByIndex(1, 0) && !record.TryAddGotRewardByIndex(1, 0), "original shared record never receives an index twice");
                string root = Path.Combine(work, "isolated-saves-" + Guid.NewGuid().ToString("N"));
                var creation = CharacterCreationOfflineService.OpenDefault(root); string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "古遗物馈赠";
                Check(creation.TryCreateCharacter(slot, draft, out string error), error);
                Check(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), error);
                var slots = new ProfileSlotCatalog(root); var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
                string file = slots.GetProgressPath(slot); const long now = 1800000000;
                var gifts = new OfflineTreasureGiftService(profile, catalog, rules);
                int stars = catalog.Groups(15).Single(), sands = catalog.Groups(71).Single();
                byte[] checkpoint = File.ReadAllBytes(file);
                Check(gifts.ReadGroup(stars).CanRewardsMaxIndex == -1 && gifts.ReadGroup(sands).CanRewardsMaxIndex == -1
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint), "new profile gift queries are read-only and create no checkpoints");
                int[] ids = rules.Treasures.Take(3).Select(row => row.ClassId).ToArray();
                Check(profile.ApplyInventoryTransaction("gifts:owned-fixture", save => {
                    foreach (int id in ids) save.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure { ClassId = id, Star = id == ids[2] ? 9 : id == ids[0] ? 2 : 1 });
                    foreach (int id in ids.Take(2)) save.Player.Inventory.Add(new OfflineItemStack { ItemId = id, Count = 1 });
                }).IsApplied, "seed isolated actual owned and unowned treasure records");
                checkpoint = File.ReadAllBytes(file);
                Check(gifts.Progress(15) == 3 && gifts.ReadGroup(stars).CanRewardsMaxIndex == 0
                    && profile.Save.Player.CharacterProperties.TreasureGiftAchievements.Count == 0
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint), "owned unslotted stars count once; unowned state and queries cannot create progress or claims");
                var notifications = new List<string>();
                gifts.ProgressUpdated += group => { Check(File.ReadAllText(file).Contains("gifts:first"), "eligible-index events follow the durable claim receipt"); notifications.Add("progress:" + group); };
                gifts.RewardIndexReceived += index => notifications.Add("index:" + index);
                gifts.RewardGroupReceived += group => notifications.Add("group:" + group);
                gifts.RewardsReceivedBatch += () => notifications.Add("batch");
                var first = catalog.Get(stars, 0); var balances = first.Rewards.ToDictionary(row => row.Key, row => profile.InventoryCount(row.Key));
                var claim = gifts.Claim(stars, 1, false, "gifts:first", now);
                Check(claim.Transaction.IsApplied && claim.ClaimedIds.SequenceEqual(new[] { first.Id }) && claim.ErrorCode == 0,
                    "first actual gift request commits the original generated achievement identity");
                foreach (var reward in first.Rewards) Check(profile.InventoryCount(reward.Key) == balances[reward.Key] + reward.Value, "actual original gift item grant");
                Check(notifications.SequenceEqual(new[] { "progress:" + stars, "index:0", "group:" + stars }), "original post-commit progress/index/group event order");
                checkpoint = File.ReadAllBytes(file); int notified = notifications.Count;
                Check(gifts.Claim(stars, 1, false, "gifts:first", now).Transaction.Status == ProgressionResultStatus.Unchanged
                    && notifications.Count == notified && File.ReadAllBytes(file).SequenceEqual(checkpoint), "request replay cannot duplicate items, records, events or file writes");
                var unavailable = gifts.Claim(stars, 1, false, "gifts:not-earned", now);
                Check(!unavailable.Transaction.IsApplied && unavailable.ErrorCode == 1220 && unavailable.ClaimedIds.Count == 0
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint), "original no-reward error cannot skip the next target");
                Check(profile.ApplyInventoryTransaction("gifts:more-stars", save => save.Player.CharacterProperties.Treasures.First(row => row.ClassId == ids[0]).Star = 5).IsApplied,
                    "increase actual owned star state to the next original target");
                var zero = gifts.Claim(stars, 0, false, "gifts:zero", now);
                Check(zero.Transaction.IsApplied && zero.ClaimedIds.Count == 0 && zero.Rewards.Count == 0
                    && gifts.ReadGroup(stars).GotRewardMaxIndex == 0 && notifications.Last() == "group:" + stars,
                    "original zero-count request refreshes eligibility and emits its group callback without receiving an index");
                checkpoint = File.ReadAllBytes(file); notified = notifications.Count;
                Check(gifts.RefreshFromSave().Status == ProgressionResultStatus.Unchanged
                    && notifications.Count == notified && File.ReadAllBytes(file).SequenceEqual(checkpoint),
                    "unchanged eligible-record refresh writes no save and publishes no event");
                checkpoint = File.ReadAllBytes(file); byte[] backup = File.ReadAllBytes(file + ".bak");
                notified = notifications.Count; var second = catalog.Get(stars, 1); balances = second.Rewards.ToDictionary(row => row.Key, row => profile.InventoryCount(row.Key));
                Directory.CreateDirectory(file + ".tmp");
                try {
                    var failed = gifts.Claim(stars, 1, false, "gifts:retry", now);
                    Check(!failed.Transaction.IsApplied && failed.ClaimedIds.Count == 0 && failed.Rewards.Count == 0
                        && gifts.ReadGroup(stars).GotRewardMaxIndex == 0 && notifications.Count == notified,
                        "post-mutation write failure rolls back gift records, results and callbacks");
                    foreach (var reward in balances) Check(profile.InventoryCount(reward.Key) == reward.Value, "failed write grants no inventory");
                    Check(File.ReadAllBytes(file).SequenceEqual(checkpoint) && File.ReadAllBytes(file + ".bak").SequenceEqual(backup),
                        "failed gift write preserves both actual primary and backup bytes");
                }
                finally { Directory.Delete(file + ".tmp"); }
                Check(gifts.Claim(stars, 1, false, "gifts:retry", now).Transaction.IsApplied && gifts.ReadGroup(stars).GotRewardMaxIndex == 1,
                    "same request recovers after write obstruction without consuming the receipt on failure");
                Check(profile.ApplyInventoryTransaction("gifts:sands-fixture", save => save.Player.CharacterProperties.TreasureStrengtheningSandsSpent = catalog.Get(sands, 0).Target).IsApplied,
                    "seed only the separately recorded strengthening expenditure counter");
                var sandClaim = gifts.Claim(sands, -1, true, "gifts:sands", now);
                Check(sandClaim.Transaction.IsApplied && sandClaim.ClaimedIds.Count > 0 && notifications.Last() == "batch"
                    && gifts.ReadGroup(stars).GotRewardMaxIndex == 1, "same-type batch claims strengthening gifts without consuming star gifts");
                var reopened = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
                var restored = new OfflineTreasureGiftService(reopened, catalog, rules); checkpoint = File.ReadAllBytes(file);
                Check(restored.ReadGroup(stars).GotRewardMaxIndex == 1 && restored.ReadGroup(sands).GotRewardMaxIndex == sandClaim.ClaimedIds.Count - 1
                    && restored.Progress(71) == catalog.Get(sands, 0).Target && File.ReadAllBytes(file).SequenceEqual(checkpoint),
                    "actual profile cold restoration retains both independent gift records and read-only counters");
                var old = JObject.Parse(File.ReadAllText(file)); ((JObject)old["Player"]["CharacterProperties"]).Remove("TreasureGiftAchievements");
                File.WriteAllText(file, old.ToString()); profile.Reload(); checkpoint = File.ReadAllBytes(file);
                Check(profile.Save.Player.CharacterProperties.TreasureGiftAchievements.Count == 0 && gifts.ReadGroup(stars).GotRewardMaxIndex == -1
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint), "absent legacy gift fields normalize in memory without inventing historical claims");
                UnityEngine.Debug.Log("TREASURE_GIFTS_RUNTIME_PASSED: " + checks + " checks; original generated thresholds, sequential rewards, actual shared inventory, owned-star and strengthening counters, atomic save/receipt/events, write-failure rollback, replay and cold restoration.");
                EditorApplication.Exit(0);
            }
            catch (Exception error) { UnityEngine.Debug.LogException(error); EditorApplication.Exit(1); }
        }
    }
}
