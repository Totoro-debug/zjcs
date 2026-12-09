using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.Partners;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeCurrencyUI
{
    public sealed class OfflineWishQuickBuyOperations : IOfflineWishQuickBuyOperations
    {
        readonly OfflineHomeMoneyQuickBuy shared;
        readonly OfflineHomeCurrencyAssets assets;
        public OfflineWishQuickBuyOperations(OfflineMainlineProgressSession profile, OfflineHomeCurrencyAssets assets = null)
        {
            assets = assets ? assets : OfflineHomeCurrencyAssets.LoadDefault();
            this.assets = assets;
            var conditions = new PartnerConditionRules(_ => Array.Empty<Dictionary<string, object>>());
            shared = new OfflineHomeMoneyQuickBuy(profile, assets, assets.CreateLocalQuickBuyCalendar(),
                (node, save) => conditions.IsMet(node.ToObject<Dictionary<string, object>>(), new ConditionPlayer(save.Player)),
                (_, id) => false);
        }
        public bool CanBuy(int itemId, long count) => shared.CanBuy(itemId, count);
        public long GetAwardCount(int itemId, long count) => shared.GetAwardCount(itemId, count);
        public ProgressionResult Buy(int itemId, long count, long nowUnixSeconds, string receiptId)
        {
            var result = shared.BuyWithReceipt(receiptId, itemId, count, DateTimeOffset.FromUnixTimeSeconds(nowUnixSeconds).UtcDateTime);
            if (result.Message == "24206") result.Message = assets.Text("QUICK_BUY_DAILY_LIMIT");
            else if (result.Message == "24201" || result.Message == "Original quick-buy condition is not met.")
                result.Message = assets.Text("QUICK_BUY_CONDITION_NOT_MET");
            else if (result.Message == "Insufficient currency or original purchase limit reached.") result.Message = "货币不足";
            else if (result.Message == "Original quick-buy configuration is unavailable.") result.Message = "该材料没有快捷购买配置";
            return result;
        }

        public WishResultCode ResultCode(ProgressionResult result)
        {
            if (result.Status == ProgressionResultStatus.Applied) return WishResultCode.Applied;
            if (result.Status == ProgressionResultStatus.Unchanged) return WishResultCode.Unchanged;
            if (result.Status == ProgressionResultStatus.NotReady) return WishResultCode.NotReady;
            if (result.Message == "货币不足") return WishResultCode.InsufficientItems;
            if (result.Message == assets.Text("QUICK_BUY_DAILY_LIMIT")) return WishResultCode.DailyLimit;
            if (result.Message == assets.Text("QUICK_BUY_CONDITION_NOT_MET") || result.Message == "该材料没有快捷购买配置")
                return WishResultCode.ConditionNotMet;
            return WishResultCode.InvalidState;
        }

        // Selected quick-buy rows use the formal Level and HasItem leaves.
        sealed class ConditionPlayer : IPartnerConditionPlayer
        {
            readonly OfflinePlayerProgress player;
            public ConditionPlayer(OfflinePlayerProgress player) { this.player = player; }
            public int BaseLevel => player.Level;
            public long GetItemAmount(int id) => player.Inventory.Where(row => row.ItemId == id).Sum(row => row.Count);
            public bool IsMapAccessible(int id) => throw new NotSupportedException("Quick-buy condition closure changed.");
            public bool RegionIsActived(int id, int region) => throw new NotSupportedException("Quick-buy condition closure changed.");
            public bool HasNpc(int id) => throw new NotSupportedException("Quick-buy condition closure changed.");
        }
    }
}
