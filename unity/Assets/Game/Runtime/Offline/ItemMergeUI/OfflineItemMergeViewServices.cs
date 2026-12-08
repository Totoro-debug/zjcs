using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeConditions;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.ProfessionUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using SourceOperate = Zjcs.Official.TreasureTaskRules.SourceOperate;

namespace Zjcs.Offline.ItemMergeUI
{
    // A presentation packet for an already committed transaction. Showing it
    // never grants inventory a second time.
    public sealed class OfflineItemMergeReward
    {
        public readonly int ItemId;
        public readonly long Amount;
        public readonly string RequestId;
        public SourceOperate Source => SourceOperate.ItemMerge;
        internal OfflineItemMergeReward(int itemId, long amount, string requestId)
        { ItemId = itemId; Amount = amount; RequestId = requestId; }
    }

    public sealed class OfflineItemMergeViewServices : IItemMergeViewServices, IItemMergeHomeInventory, IProfessionItemPlayer, IDisposable
    {
        private readonly OfflineMainlineProgressSession profile;
        private readonly OfflineItemMergeAssets assets;
        private readonly OfflineItemMergeCatalog catalog;
        private readonly OfflineItemMergeViewLimits limits;
        private readonly OfflineItemMergeService merge;
        private readonly ItemMergeViewComparer comparer;
        private readonly ProfessionAwardManager<object> awards;
        private readonly Action<OfflineItemMergeReward, string> showAward;
        private readonly Action<Action> dispatchResponse;
        private readonly Action<ItemMergeResult> failed;
        private readonly Action<Action<ComposeTargetDialog>> popup;
        private readonly Action close;
        private readonly Action<string, object[]> broadcast;
        private readonly OfflineNativeInventoryView inventory;
        private readonly List<Func<object, bool>> handlers = new List<Func<object, bool>>();
        private bool disposed;
        public IHomeConditionPlayer Conditions { get; }
        public IItemMergeInventory Player => this;
        public bool PlayerAvailable => !disposed;
        public bool AwardManagerAvailable => true;
        public OfficialItemMergeRules Rules => merge.Rules;
        public ItemMergeInfo[] Recipes => catalog.CreateRecipes();
        public event Action<IProfessionItemData, long, object> OnItemCountUpdate {
            add => inventory.OnItemCountUpdate += value;
            remove => inventory.OnItemCountUpdate -= value;
        }

        public OfflineItemMergeViewServices(OfflineMainlineProgressSession profile, OfflineItemMergeAssets assets,
            OfflineItemMergeCatalog catalog, OfflineItemMergeViewLimits limits, IHomeConditionPlayer conditions,
            ProfessionAwardManager<object> awards, Action<OfflineItemMergeReward, string> showAward,
            Action<Action> dispatchResponse, Action<ItemMergeResult> failed,
            Action<Action<ComposeTargetDialog>> popup, Action close, Action<string, object[]> broadcast,
            Func<int, bool> canExpire, Func<object, bool> canGetFromMap)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.catalog = catalog ?? throw new ArgumentNullException(nameof(catalog));
            this.limits = limits ?? throw new ArgumentNullException(nameof(limits));
            Conditions = conditions ?? throw new ArgumentNullException(nameof(conditions));
            this.awards = awards ?? throw new ArgumentNullException(nameof(awards));
            this.showAward = showAward ?? throw new ArgumentNullException(nameof(showAward));
            this.dispatchResponse = dispatchResponse ?? throw new ArgumentNullException(nameof(dispatchResponse));
            this.failed = failed ?? throw new ArgumentNullException(nameof(failed));
            this.popup = popup ?? throw new ArgumentNullException(nameof(popup));
            this.close = close ?? throw new ArgumentNullException(nameof(close));
            this.broadcast = broadcast ?? throw new ArgumentNullException(nameof(broadcast));
            merge = new OfflineItemMergeService(profile, catalog, limits.IsTransactionLimited);
            comparer = new ItemMergeViewComparer(item => (ItemType)assets.Item(item.ClassId).ItemType,
                item => assets.Item(item.ClassId).Rank, assets.Data.PlayerExpItemId);
            inventory = new OfflineNativeInventoryView(profile, GetItem, () => assets.Data.Items.Select(item => item.ClassId),
                canExpire, canGetFromMap);
        }

        public long GetItemAmount(int itemId) => inventory.GetItemAmount(itemId);
        public IProfessionItemInfo GetItem(int itemId) => assets.Item(itemId);
        public ItemType GetItemType(IProfessionItemInfo item) => (ItemType)assets.Item(item.ClassId).ItemType;
        public bool IsFunctionLimited(int itemId) => limits.IsLimited(this, itemId);
        public IItemMergeViewLimit GetLimit(int itemId) => limits.GetLimit(itemId);
        public bool ShowCanMergeRedDot(ItemType type) => assets.Data.ShowCanMergeRedDotItemTypes.Contains((int)type);
        public int CompareItems(IProfessionItemInfo left, IProfessionItemInfo right) => comparer.DefaultComparer(left, right);
        public bool CanGetItemFromMapLocation(object location) => inventory.CanGetItemFromMapLocation(location);
        public IProfessionItemData GetItemData(int id) => inventory.GetItemData(id);
        public void RegisterRewardHandler(Func<object, bool> handler)
        { EnsureAlive(); handlers.Add(handler); awards.RegisterHandler(handler); }
        public void RemoveRewardHandler(Func<object, bool> handler)
        { handlers.Remove(handler); awards.RemoveHandler(handler); }
        public bool IsMergeReward(object message) => message is OfflineItemMergeReward reward && reward.Source == SourceOperate.ItemMerge;
        public void ShowAward(object message, string titleKey)
        {
            if (!(message is OfflineItemMergeReward reward)) throw new ArgumentException("Use the committed merge reward packet.", nameof(message));
            showAward(reward, titleKey);
        }
        public void PopupTargets(Action<ComposeTargetDialog> initialize) { EnsureAlive(); popup(initialize); }
        public void CloseTargets() => close();
        public void Broadcast(string key, params object[] arguments) => broadcast(key, arguments);

        public void Merge(int itemId, long amount, Action complete)
        {
            EnsureAlive();
            Synchronize();
            string request = "native-merge-" + Guid.NewGuid().ToString("N");
            var result = merge.Merge(itemId, amount, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), request);
            if (!result.IsApplied) { failed(result); return; }
            var reward = new OfflineItemMergeReward(itemId, amount, request);
            PublishCounts(Rules.GetMaterials(itemId, amount).Keys.Concat(new[] { itemId }), reward);
            awards.ShowAward(reward);
            dispatchResponse(() => {
                if (!disposed) complete?.Invoke();
            });
        }

        // The window owner calls this after other local commits or save reloads.
        public void Synchronize()
        {
            if (disposed) return;
            inventory.Synchronize();
        }
        private void PublishCounts(IEnumerable<int> ids, object source)
        {
            inventory.PublishCounts(ids, source);
        }
        private void EnsureAlive()
        { if (disposed) throw new ObjectDisposedException(nameof(OfflineItemMergeViewServices)); }
        public void Dispose()
        {
            if (disposed) return;
            foreach (var handler in handlers) awards.RemoveHandler(handler);
            handlers.Clear(); inventory.Dispose(); disposed = true;
        }
    }
}
