namespace Zjcs.Offline.Progression
{
    // The wish module consumes the common quick-buy transaction without a UI dependency.
    public interface IOfflineWishQuickBuyOperations
    {
        bool CanBuy(int itemId, long count);
        long GetAwardCount(int itemId, long count);
        WishResultCode ResultCode(ProgressionResult result);
        ProgressionResult Buy(int itemId, long count, long nowUnixSeconds, string receiptId);
    }
}
