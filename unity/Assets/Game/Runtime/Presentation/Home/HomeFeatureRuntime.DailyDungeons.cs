using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;

namespace Zjcs.Presentation.Home
{
    public sealed class DailyDungeonClaimRewardDisplayItem
    {
        public int ItemId { get; }
        public long Count { get; }
        public bool IsGradeReward { get; }
        public DailyDungeonClaimRewardDisplayItem(int itemId, long count, bool isGradeReward = false)
        { ItemId = itemId; Count = count; IsGradeReward = isGradeReward; }
    }

    public sealed partial class HomeFeatureRuntime
    {
        public bool ClaimDailyDungeonLeaderboardGift(int id)
        {
            if (dailyDungeons == null || profile == null) return false;
            bool claimed = dailyDungeons.ClaimLeaderboardGift(id, (receipt, rewards) =>
            {
                long now = Now();
                ProgressionResult result = profile.ApplyInventoryTransaction(receipt, save =>
                {
                    foreach (DailyDungeonAchievementReward reward in rewards)
                        if (!OfflineInventoryOperations.Grant(save.Player, reward.ItemId, reward.Count, now).IsApplied)
                            throw new InvalidOperationException("Daily dungeon leaderboard gift could not be saved.");
                });
                return result.Status == ProgressionResultStatus.Applied
                    || result.Status == ProgressionResultStatus.Unchanged || result.Status == ProgressionResultStatus.Ready;
            });
            if (claimed) { ReloadContext(); hud?.RefreshAll(); }
            return claimed;
        }

        private OfflineDailyDungeonSettlementModule DungeonSettlement()
        {
            EnsureProgression();
            return new OfflineDailyDungeonSettlementModule(dailyDungeons, profile, progression, Now);
        }

        public bool ClaimDailyDungeonRewards(string claimId, int times,
            out IReadOnlyList<DailyDungeonClaimRewardDisplayItem> rewards, out bool hasRewardDetails)
        {
            DailyDungeonSettlementResult result = CommitDailyDungeonClaim(claimId, times);
            hasRewardDetails = result.HasRewardDetails;
            rewards = result.Items.Select(value => new DailyDungeonClaimRewardDisplayItem(value.ItemId, value.Count, value.IsGradeReward)).ToArray();
            return result.Committed;
        }

        public Zjcs.Offline.DungeonSettlementUI.OfflineDailyDungeonPublicClaimSession CreateDailyDungeonClaimSession(
            string claimId, Zjcs.Offline.DungeonSettlementUI.IDailyDungeonClaimWindows windows)
            => new Zjcs.Offline.DungeonSettlementUI.OfflineDailyDungeonPublicClaimSession(
                () => dailyDungeons, CommitDailyDungeonClaim, claimId, windows,
                () => DateTimeOffset.FromUnixTimeSeconds(Now()).LocalDateTime);

        public void BindDailyDungeonClaimControl(
            Zjcs.Official.DungeonSettlementUI.DailyDungeonCostMoneyContent control,
            DailyDungeonPendingClaimSave pending, Zjcs.Offline.DungeonSettlementUI.IDailyDungeonClaimWindows windows)
        {
            if(control==null)throw new ArgumentNullException(nameof(control));
            if(pending?.run==null)throw new ArgumentNullException(nameof(pending));
            var binding=control.gameObject.AddComponent<Zjcs.Offline.DungeonSettlementUI.OfflineDailyDungeonClaimBinding>();
            var created=pending.run.finishedAtUtcTicks>0
                ?new DateTime(pending.run.finishedAtUtcTicks,DateTimeKind.Utc).ToLocalTime()
                :DateTimeOffset.FromUnixTimeSeconds(pending.run.finishedAtUnixSeconds).LocalDateTime;
            binding.Bind(control,CreateDailyDungeonClaimSession(pending.id,windows),
                new Zjcs.Official.DungeonSettlementUI.DailyDungeonClaimBattleInfo{DungeonBattleId=pending.run.dungeonId},
                new Zjcs.Official.DungeonSettlementUI.DailyDungeonClaimResultInfo{
                    Difficulty=(Zjcs.Official.DungeonSettlementUI.DailyDungeonDifficulty)pending.run.difficulty,CreateTime=created});
        }

        private DailyDungeonSettlementResult CommitDailyDungeonClaim(string claimId, int times)
        {
            DailyDungeonSettlementResult result = DungeonSettlement().Claim(claimId, times);
            if (result.InventoryCommitted) { ReloadContext(); hud?.RefreshAll(); }
            return result;
        }

        public IReadOnlyList<DailyDungeonClaimRewardDisplayItem> PreviewDailyDungeonRewards(string claimId,
            int times, out bool hasRewardDetails)
        {
            DailyDungeonSettlementResult result = DungeonSettlement().Preview(claimId, times);
            hasRewardDetails = result.HasRewardDetails;
            return result.Items.Select(value => new DailyDungeonClaimRewardDisplayItem(value.ItemId, value.Count, value.IsGradeReward))
                .ToArray();
        }

        public IReadOnlyList<DailyDungeonRewardPreviewItem> PreviewDailyDungeonDetailRewards(
            int dungeonId, int difficulty, IDailyDungeonRewardItemMetadataAdapter itemMetadata)
        {
            if (dailyDungeons == null || profile == null) return Array.Empty<DailyDungeonRewardPreviewItem>();
            return DungeonSettlement().PreviewCatalogRewards(dungeonId, difficulty, itemMetadata);
        }

        public bool SettleDailyDungeonRooms(string receipt, DailyDungeonRunSave run)
        {
            DailyDungeonSettlementResult result = DungeonSettlement().SettleClearedRooms(receipt, run);
            if (result.Committed) { ReloadContext(); hud?.RefreshAll(); }
            return result.Committed;
        }
    }
}
