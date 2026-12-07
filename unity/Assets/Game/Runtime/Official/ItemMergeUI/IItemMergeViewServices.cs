using System;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.ProfessionUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;

namespace Zjcs.Official.ItemMergeUI
{
    public readonly struct ItemMergeViewText
    {
        public readonly string Key;
        public readonly object[] Args;
        public ItemMergeViewText(string key, params object[] args) { Key = key; Args = args; }
    }

    public interface IItemMergeViewLimit
    {
        bool IsMet(IItemMergeInventory player);
        ItemMergeViewText GetLimitText();
        bool TryGetLimitDescribable(IItemMergeInventory player, out ItemMergeViewText text);
    }

    // Application calls consumed by the original merge UI. The scene owns the
    // inventory, parsers, windows, reward dispatch and transaction completion.
    public interface IItemMergeViewServices
    {
        IItemMergeInventory Player { get; }
        bool PlayerAvailable { get; }
        bool AwardManagerAvailable { get; }
        OfficialItemMergeRules Rules { get; }
        ItemMergeInfo[] Recipes { get; }
        IProfessionItemInfo GetItem(int itemId);
        ItemType GetItemType(IProfessionItemInfo item);
        bool IsFunctionLimited(int itemId);
        IItemMergeViewLimit GetLimit(int itemId);
        bool ShowCanMergeRedDot(ItemType itemType);
        int CompareItems(IProfessionItemInfo left, IProfessionItemInfo right);
        event Action<IProfessionItemData, long, object> OnItemCountUpdate;
        void RegisterRewardHandler(Func<object, bool> handler);
        void RemoveRewardHandler(Func<object, bool> handler);
        bool IsMergeReward(object message);
        void ShowAward(object message, string titleKey);
        void Merge(int itemId, long amount, Action complete);
        void PopupTargets(Action<ComposeTargetDialog> initialize);
        void CloseTargets();
        void Broadcast(string key, params object[] arguments);
    }
}
