using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using R = Zjcs.Official.AchievementRules.OfficialAchievementRewardRecord;

namespace Zjcs.Offline.Progression
{
    public sealed class TreasureGiftGroupSnapshot
    {
        public int Group, Type, Count, CanRewardsMaxIndex, GotRewardMaxIndex;
        public long Progress;
    }
    public sealed class TreasureGiftClaimResult
    {
        public ProgressionResult Transaction { get; internal set; }
        public int ErrorCode { get; internal set; }
        public IReadOnlyList<int> ClaimedIds { get; internal set; } = Array.Empty<int>();
        public IReadOnlyDictionary<int, long> Rewards { get; internal set; }
            = new ReadOnlyDictionary<int, long>(new Dictionary<int, long>());
    }

    // The shared profile owns progress, sequential reward checkpoints, item
    // grants and the request receipt. UI reads neither initialize nor save them.
    public sealed class OfflineTreasureGiftService
    {
        readonly OfflineMainlineProgressSession profile;
        readonly OfflineTreasureGiftCatalog catalog;
        readonly OfflineTreasureCatalog treasures;
        public event Action<int> ProgressUpdated, RewardIndexReceived, RewardGroupReceived;
        public event Action RewardsReceivedBatch;
        public OfflineTreasureGiftService(OfflineMainlineProgressSession profile, OfflineTreasureGiftCatalog catalog,
            OfflineTreasureCatalog treasures)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.catalog = catalog ?? throw new ArgumentNullException(nameof(catalog));
            this.treasures = treasures ?? throw new ArgumentNullException(nameof(treasures));
        }
        public OfflineTreasureGiftCatalog Catalog => catalog;
        public long Progress(int type) => Progress(profile.Save.Player, type);
        long Progress(OfflinePlayerProgress player, int type)
        {
            if (type == 71) return player.CharacterProperties.TreasureStrengtheningSandsSpent;
            if (type != 15) throw new ArgumentOutOfRangeException(nameof(type));
            // Original Player.GetTreasureStarCountByAllTreasures: each owned
            // treasure contributes its saved star, including unslotted items.
            var owned = new HashSet<int>(player.Inventory.Where(row => row.Count > 0 && treasures.GetTreasure(row.ItemId) != null)
                .Select(row => row.ItemId));
            long count = 0;
            foreach (var item in player.CharacterProperties.Treasures)
                if (owned.Contains(item.ClassId)) count = checked(count + item.Star);
            return count;
        }
        public TreasureGiftGroupSnapshot ReadGroup(int group)
        {
            int type = catalog.Type(group);
            if (type == 0) throw new ArgumentOutOfRangeException(nameof(group));
            var records = ReadRecords(profile.Save.Player);
            Refresh(profile.Save.Player, records, new[] { group }, null);
            records.TryGetValue(group, out var record);
            return new TreasureGiftGroupSnapshot { Group = group, Type = type, Count = catalog.Count(group),
                Progress = Progress(profile.Save.Player, type), CanRewardsMaxIndex = record?.CanRewardsMaxIndex ?? -1,
                GotRewardMaxIndex = record?.GotRewardMaxIndex ?? -1 };
        }
        Dictionary<int, R> ReadRecords(OfflinePlayerProgress player)
        {
            var records = new Dictionary<int, R>();
            foreach (var row in player.CharacterProperties.TreasureGiftAchievements) {
                int count = catalog.Count(row.GroupId);
                if (count == 0 || row.CanRewardsMaxIndex >= count || row.GotRewardMaxIndex >= count)
                    throw new FormatException("Unknown saved treasure gift group or generated index.");
                records.Add(row.GroupId, new R(UnityEngine.Debug.LogError) {
                    CanRewardsMaxIndex = row.CanRewardsMaxIndex, GotRewardMaxIndex = row.GotRewardMaxIndex });
            }
            return records;
        }
        void Refresh(OfflinePlayerProgress player, Dictionary<int, R> records, IEnumerable<int> groups, List<Action> pending)
        {
            foreach (int group in groups) {
                int max = catalog.MaximumCompletedIndex(group, Progress(player, catalog.Type(group)));
                // Original RecordAchievementRewardByMaxIndex ignores -1.
                if (max < 0) continue;
                if (!records.TryGetValue(group, out var record)) records.Add(group, record = new R(UnityEngine.Debug.LogError));
                if (record.TrySetCanRewardsMaxIndex(max)) pending?.Add(() => ProgressUpdated?.Invoke(group));
            }
        }
        static bool Store(OfflinePlayerProgress player, Dictionary<int, R> records)
        {
            bool changed = false;
            foreach (var pair in records) {
                var target = player.CharacterProperties.TreasureGiftAchievements.FirstOrDefault(row => row.GroupId == pair.Key);
                if (target == null) {
                    player.CharacterProperties.TreasureGiftAchievements.Add(target = new OfflineAchievementGroupProgress { GroupId = pair.Key });
                    changed = true;
                }
                if (target.CanRewardsMaxIndex != pair.Value.CanRewardsMaxIndex || target.GotRewardMaxIndex != pair.Value.GotRewardMaxIndex) changed = true;
                target.CanRewardsMaxIndex = pair.Value.CanRewardsMaxIndex; target.GotRewardMaxIndex = pair.Value.GotRewardMaxIndex;
            }
            return changed;
        }
        public ProgressionResult RefreshFromSave()
        {
            var pending = new List<Action>();
            ProgressionResult result;
            try {
                profile.Reload();
                result = profile.ApplyCharacterMutationIfChanged(player => {
                    var records = ReadRecords(player);
                    Refresh(player, records, catalog.Groups(15).Concat(catalog.Groups(71)), pending);
                    return Store(player, records);
                });
            }
            catch (IOException error) { return Invalid(error.Message); }
            catch (UnauthorizedAccessException error) { return Invalid(error.Message); }
            catch (FormatException error) { return Invalid(error.Message); }
            if (result.IsApplied) foreach (var notify in pending) notify();
            return result;
        }
        public TreasureGiftClaimResult Claim(int group, int count, bool receiveSameType, string receipt, long nowUnixSeconds)
        {
            if (catalog.Type(group) == 0) return new TreasureGiftClaimResult { ErrorCode = 1221, Transaction = Invalid("Unknown treasure gift group.") };
            if (string.IsNullOrWhiteSpace(receipt) || receipt.Length > 160 || nowUnixSeconds < 0 || nowUnixSeconds > 253402300799L)
                return new TreasureGiftClaimResult { Transaction = Invalid("Invalid treasure gift request identity or time.") };
            var pending = new List<Action>(); var ids = new List<int>(); var rewards = new Dictionary<int, long>();
            int errorCode = 0; ProgressionResult result;
            try {
                profile.Reload();
                result = profile.ApplyInventoryTransaction(receipt, next => {
                    var records = ReadRecords(next.Player);
                    int type = catalog.Type(group);
                    int[] groups = receiveSameType ? catalog.Groups(type).ToArray() : new[] { group };
                    Refresh(next.Player, records, groups, pending);
                    foreach (int id in groups) {
                        if (receiveSameType && (!records.TryGetValue(id, out var ready) || !ready.IsAnyCanGetReward())) continue;
                        if (!records.TryGetValue(id, out var record)) {
                            if (!records.Keys.Any(key => catalog.Type(key) == type)) { errorCode = 1221; throw new InvalidOperationException("Achievement owner is unavailable."); }
                            records.Add(id, record = new R(UnityEngine.Debug.LogError));
                        }
                        if (!record.IsAnyCanGetReward()) { errorCode = 1220; throw new InvalidOperationException("No treasure gift reward is available."); }
                        int start = record.GotRewardMaxIndex + 1;
                        int actual = count >= 0 ? Math.Min(count, record.CanRewardsMaxIndex - start + 1) : record.CanRewardsMaxIndex - start + 1;
                        for (int offset = 0; offset < actual; offset++) {
                            int position = start + offset; var entry = catalog.Get(id, position);
                            if (entry == null || !record.TryAddGotRewardByIndex(next.Player.CharacterProperties.LocalActorIdentities.PlayerId, position)) break;
                            foreach (var reward in entry.Rewards) {
                                if (!OfflineInventoryOperations.Grant(next.Player, reward.Key, reward.Value, nowUnixSeconds).IsApplied)
                                    throw new InvalidOperationException("Treasure gift inventory grant failed.");
                                rewards.TryGetValue(reward.Key, out long before); rewards[reward.Key] = checked(before + reward.Value);
                            }
                            ids.Add(entry.Id); int index = position;
                            pending.Add(() => RewardIndexReceived?.Invoke(index));
                        }
                        int completedGroup = id;
                        pending.Add(() => RewardGroupReceived?.Invoke(completedGroup));
                    }
                    if (receiveSameType && ids.Count > 0) pending.Add(() => RewardsReceivedBatch?.Invoke());
                    Store(next.Player, records);
                });
            }
            catch (IOException error) { result = Invalid(error.Message); }
            catch (UnauthorizedAccessException error) { result = Invalid(error.Message); }
            catch (FormatException error) { result = Invalid(error.Message); }
            if (result.IsApplied) foreach (var notify in pending) notify();
            return new TreasureGiftClaimResult { Transaction = result, ErrorCode = errorCode,
                ClaimedIds = result.IsApplied ? ids.AsReadOnly() : (IReadOnlyList<int>)Array.Empty<int>(),
                Rewards = new ReadOnlyDictionary<int, long>(result.IsApplied ? rewards : new Dictionary<int, long>()) };
        }
        static ProgressionResult Invalid(string message) => new ProgressionResult { Status = ProgressionResultStatus.InvalidState, Message = message };
    }
}
