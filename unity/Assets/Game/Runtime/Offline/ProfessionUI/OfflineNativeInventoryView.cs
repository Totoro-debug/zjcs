using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ProfessionUI
{
    // A live view of the owning profile. Counts are cached only for change
    // notification; every item wrapper reads the actual current inventory.
    public sealed class OfflineNativeInventoryView : IProfessionItemPlayer, IDisposable
    {
        private readonly OfflineMainlineProgressSession profile;
        private readonly Func<int, IProfessionItemInfo> readItem;
        private readonly Func<IEnumerable<int>> itemIds;
        private readonly Func<int, bool> canExpire;
        private readonly Func<object, bool> canGetFromMap;
        private readonly Dictionary<int, long> counts = new Dictionary<int, long>();
        private readonly Dictionary<int, Item> items = new Dictionary<int, Item>();
        private bool disposed;
        public event Action<IProfessionItemData, long, object> OnItemCountUpdate;
        public OfflineNativeInventoryView(OfflineMainlineProgressSession profile, Func<int, IProfessionItemInfo> readItem,
            Func<IEnumerable<int>> itemIds, Func<int, bool> canExpire, Func<object, bool> canGetFromMap)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.readItem = readItem ?? throw new ArgumentNullException(nameof(readItem));
            this.itemIds = itemIds ?? throw new ArgumentNullException(nameof(itemIds));
            this.canExpire = canExpire ?? throw new ArgumentNullException(nameof(canExpire));
            this.canGetFromMap = canGetFromMap ?? throw new ArgumentNullException(nameof(canGetFromMap));
            profile.Reload();
            foreach (int id in itemIds()) counts.Add(id, GetItemAmount(id));
        }
        public long GetItemAmount(int id) => profile.InventoryCount(id);
        public bool CanGetItemFromMapLocation(object location) => canGetFromMap(location);
        public IProfessionItemData GetItemData(int id)
        {
            readItem(id);
            if (!items.TryGetValue(id, out var value)) items.Add(id, value = new Item(this, id));
            return value;
        }
        public void Synchronize()
        {
            if (disposed) return;
            profile.Reload();
            PublishCounts(itemIds(), null);
        }
        public void PublishCounts(IEnumerable<int> ids, object source)
        {
            if (disposed) return;
            foreach (int id in ids.Distinct()) {
                counts.TryGetValue(id, out long before);
                long after = GetItemAmount(id);
                counts[id] = after;
                if (after != before) OnItemCountUpdate?.Invoke(GetItemData(id), before, source);
            }
        }
        public void Dispose() { if (disposed) return; OnItemCountUpdate = null; disposed = true; }
        private sealed class Item : IProfessionItemData
        {
            private readonly OfflineNativeInventoryView owner;
            public int Id { get; }
            public Item(OfflineNativeInventoryView owner, int id) { this.owner = owner; Id = id; }
            public long Count => owner.GetItemAmount(Id);
            public IProfessionItemInfo Info => owner.readItem(Id);
            public Quality GetQuality() => Info.Quality;
            public bool CanExpire() => owner.canExpire(Id);
        }
    }
}
