using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemSources;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingMerchantSources : INationShopSourceTables, INationShopSourcePlayer, INationShopSourcePlayerShops
    {
        private readonly OfflineCookingItemSources sources;
        private readonly ProfileSlotCatalog slots;
        private readonly string slot;
        private readonly Func<OfflineMainlineSave> save;
        private readonly INationShopSourcePlayerShops generatedGoods;
        private readonly OfflineItemSourceMapTables maps;
        private readonly Dictionary<int, SortedDictionary<int, NationShopSourceLevel>> levels;
        private readonly Dictionary<int, NationShopSourceShop> shops;
        private readonly Dictionary<int, NationShopSourceGoods> goods;
        private readonly Dictionary<OfflineItemSourceCatalog.Entry, NationShopSourceData> rows = new Dictionary<OfflineItemSourceCatalog.Entry, NationShopSourceData>();
        private readonly Dictionary<int, IReadOnlyList<NationShopSourceData>> ordered = new Dictionary<int, IReadOnlyList<NationShopSourceData>>();

        // Existing fixed nation shops persist purchases in the commerce ledger.
        // A native generated-inventory owner can additionally supply live goods;
        // absent generated records retain the original saved-record fallback.
        public OfflineCookingMerchantSources(OfflineCookingItemSources sources, ProfileSlotCatalog slots, string slot,
            Func<OfflineMainlineSave> save, Func<ItemSourceFunctionType, int, bool> limited, Action<string> report,
            Func<int> frame, INationShopSourcePlayerShops generatedGoods = null)
        {
            this.sources = sources ?? throw new ArgumentNullException(nameof(sources));
            this.slots = slots ?? throw new ArgumentNullException(nameof(slots)); this.slot = slot;
            this.save = save ?? throw new ArgumentNullException(nameof(save)); this.generatedGoods = generatedGoods;
            var data = sources.Configuration;
            levels = new Dictionary<int, SortedDictionary<int, NationShopSourceLevel>>();
            foreach (var row in data["MerchantLevels"]) {
                int group = (int)row["Id"];
                if (!levels.TryGetValue(group, out var values)) levels.Add(group, values = new SortedDictionary<int, NationShopSourceLevel>());
                values[(int)row["Level"]] = new NationShopSourceLevel { ShopId = (int)row["ShopId"] };
            }
            shops = data["MerchantShops"].ToDictionary(row => (int)row["Id"], row => new NationShopSourceShop {
                FixedGoodsList = row["FixedGoodsList"].Type == Newtonsoft.Json.Linq.JTokenType.Null ? null : row["FixedGoodsList"].ToObject<List<int>>() });
            goods = data["MerchantGoods"].ToObject<NationShopSourceGoods[]>().ToDictionary(row => row.Id);
            maps = new OfflineItemSourceMapTables(data["MerchantMapSources"].ToString(), save, limited, report);
            var scope = new NationShopSourceScope(this, sources.MerchantMaxShowCount, frame,
                item => ordered.TryGetValue(item, out var values) ? values : null);
            foreach (int item in sources.Catalog.ItemIds) {
                var list = new List<NationShopSourceData>();
                foreach (var entry in sources.Catalog.GetSources(item).Where(row => row.Type == ItemSourceType.NationShop)) {
                    var merchant = sources.GetMerchant(entry);
                    var value = new NationShopSourceData(item, merchant.MapClassId, merchant.LoEntityId, merchant.ShopLevelGroupId, scope);
                    rows.Add(entry, value); list.Add(value);
                }
                if (list.Count > 0) ordered.Add(item, list.AsReadOnly());
            }
        }

        public bool IsHidden(OfflineItemSourceCatalog.Entry entry) => rows.TryGetValue(entry, out var row) ? row.IsHide(save()?.Player == null ? null : this)
            : throw new ArgumentException("Use this role's original merchant source row.", nameof(entry));
        public IReadOnlyDictionary<int, NationShopSourceLevel> GetLevelInfos(int groupId) => levels.TryGetValue(groupId, out var values) ? values : null;
        public NationShopSourceShop GetShop(int shopId) => shops.TryGetValue(shopId, out var value) ? value : null;
        public NationShopSourceGoods GetGoods(int goodsId) => goods.TryGetValue(goodsId, out var value) ? value : null;
        public bool IsMapAccessible(int mapClassId) => maps.IsMapAccessible(mapClassId);
        public INationShopSourcePlayerShops PlayerShop => this;
        public bool TryGetItemShopGoodsDataByShopId(int shopId, int itemId, bool inventoryLimit, out NationShopSourceRuntimeGoods result)
        {
            result = null;
            return generatedGoods != null && generatedGoods.TryGetItemShopGoodsDataByShopId(shopId, itemId, inventoryLimit, out result);
        }
        public IReadOnlyDictionary<int, NationShopSourceRecord> ShopRecordManager
        {
            get {
                if (generatedGoods != null) return generatedGoods.ShopRecordManager;
                var ledger = OfflineCommerceSession.ReadSavedState(slots, slot, save().Player);
                var records = new Dictionary<int, NationShopSourceRecord>();
                foreach (var shop in shops) {
                    var record = new NationShopSourceRecord();
                    foreach (int id in shop.Value.FixedGoodsList ?? new List<int>()) {
                        long count = OfflineNationShopService.ReadPurchasedCount(ledger, id);
                        if (count > 0) record.BuyCounts.Add(id, count);
                    }
                    if (record.BuyCounts.Count > 0) records.Add(shop.Key, record);
                }
                return records;
            }
        }
        public long GetShopGoodsTotalBuyCount(NationShopSourceRuntimeGoods value)
        {
            if (generatedGoods != null) return generatedGoods.GetShopGoodsTotalBuyCount(value);
            var ledger = OfflineCommerceSession.ReadSavedState(slots, slot, save().Player);
            return OfflineNationShopService.ReadPurchasedCount(ledger, value.GoodId);
        }
        public bool IsShopGoodsSoldOut(NationShopSourceRuntimeGoods value) => NationShopSourceStock.IsSoldOut(this, value);
    }
}
