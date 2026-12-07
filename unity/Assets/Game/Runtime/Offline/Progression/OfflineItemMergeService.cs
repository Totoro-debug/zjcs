using System;
using System.Linq;
using Zjcs.Official.ItemMerge;
using SourceOperate = Zjcs.Official.TreasureTaskRules.SourceOperate;

namespace Zjcs.Offline.Progression
{
    public enum ItemMergeResultCode { Applied, Unchanged, InvalidArgument, Locked, NotReady, SaveRejected }

    public sealed class ItemMergeResult
    {
        public ItemMergeResultCode Code { get; internal set; }
        public bool IsApplied => Code == ItemMergeResultCode.Applied;
        public string Message { get; internal set; }
    }

    // One transaction for the original direct recipe costs and produced items.
    // Qualification is supplied by the real function/condition owner, including
    // the requested product. Recursive merge queries never spend inventory.
    public sealed class OfflineItemMergeService
    {
        private readonly OfflineMainlineProgressSession profile;
        private readonly Func<OfflineMainlineSave, int, bool> isLimited;
        public OfficialItemMergeRules Rules { get; }

        public OfflineItemMergeService(OfflineMainlineProgressSession profile, OfflineItemMergeCatalog catalog,
            Func<OfflineMainlineSave, int, bool> isLimited)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.isLimited = isLimited ?? throw new ArgumentNullException(nameof(isLimited));
            Rules = (catalog ?? throw new ArgumentNullException(nameof(catalog))).CreateRules();
        }

        public ItemMergeResult Merge(int itemId, long amount, long nowUnixSeconds, string requestId)
        {
            string receipt = "item-merge:" + requestId;
            if (itemId <= 0 || amount <= 0 || nowUnixSeconds < 0 || string.IsNullOrWhiteSpace(requestId)
                || receipt.Length > 160 || Rules.Get(itemId) == null)
                return Result(ItemMergeResultCode.InvalidArgument);
            // Every recipe in the verified current input produces one item per
            // requested unit. Reject a changed, unverified output interpretation.
            var recipe = Rules.Get(itemId);
            if (recipe.Count != 1 || recipe.LevelFactorId != 0)
                return Result(ItemMergeResultCode.InvalidArgument, "Unverified merge output multiplier.");
            try {
                profile.Reload();
                if (profile.Save.Player.AppliedInventoryEventIds.Contains(receipt)) return Result(ItemMergeResultCode.Unchanged);
                if (isLimited(profile.Save, itemId)) return Result(ItemMergeResultCode.Locked);
                if (Rules.CalcCanMergeAmout(new Inventory(profile.Save.Player, nowUnixSeconds), itemId) < amount)
                    return Result(ItemMergeResultCode.NotReady);
                var materials = Rules.GetMaterials(itemId, amount);
                var committed = profile.ApplyInventoryTransaction(receipt, save => {
                    if (isLimited(save, itemId)) throw new InvalidOperationException("Merge qualification changed.");
                    if (Rules.CalcCanMergeAmout(new Inventory(save.Player, nowUnixSeconds), itemId) < amount)
                        throw new InvalidOperationException("Merge materials changed.");
                    foreach (var material in materials)
                        if (!OfflineInventoryOperations.ConsumeFromSource(save.Player, material.Key, material.Value,
                            nowUnixSeconds, SourceOperate.ItemMerge).IsApplied)
                            throw new InvalidOperationException("Cannot consume an original merge material.");
                    if (!OfflineInventoryOperations.GrantFromSource(save.Player, itemId, amount,
                        nowUnixSeconds, SourceOperate.ItemMerge).IsApplied)
                        throw new InvalidOperationException("Cannot grant the original merge product.");
                });
                return committed.IsApplied ? Result(ItemMergeResultCode.Applied)
                    : committed.Status == ProgressionResultStatus.Unchanged ? Result(ItemMergeResultCode.Unchanged)
                    : Result(ItemMergeResultCode.SaveRejected, committed.Message);
            }
            catch (Exception error) { return Result(ItemMergeResultCode.SaveRejected, error.Message); }
        }

        private static ItemMergeResult Result(ItemMergeResultCode code, string message = null)
            => new ItemMergeResult { Code = code, Message = message ?? string.Empty };

        private sealed class Inventory : IItemMergeInventory
        {
            private readonly OfflinePlayerProgress player;
            private readonly DateTime now;
            public Inventory(OfflinePlayerProgress player, long unixSeconds)
            { this.player = player; now = DateTimeOffset.FromUnixTimeSeconds(unixSeconds).UtcDateTime; }
            public long GetItemAmount(int itemId)
                => OfflineItemAutoIncrease.Count(player.Inventory.FirstOrDefault(row => row.ItemId == itemId), now);
        }
    }
}
