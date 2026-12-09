using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Official.ItemSources;

namespace Zjcs.Offline.CookingUI
{
    // Shared source catalog retains every original row. Merchant fields belong
    // to that exact row, including multiple merchants for the same material.
    public sealed class OfflineCookingItemSources
    {
        public sealed class Merchant
        {
            public readonly int MapClassId, Region, LoEntityId, EntityClassId, ShopLevelGroupId;
            internal Merchant(JToken row)
            {
                MapClassId = (int)row["MapClassId"]; Region = (int)row["Region"];
                LoEntityId = (int)row["LoEntityId"]; EntityClassId = (int)row["EntityClassId"];
                ShopLevelGroupId = (int)row["ShopLevelGroupId"];
                if (MapClassId <= 0 || Region < 0 || LoEntityId <= 0 || EntityClassId <= 0 || ShopLevelGroupId < 0)
                    throw new FormatException("Bind the original cooking merchant placement and shop group.");
            }
        }
        private readonly Dictionary<OfflineItemSourceCatalog.Entry, Merchant> merchants = new Dictionary<OfflineItemSourceCatalog.Entry, Merchant>();
        public OfflineItemSourceCatalog Catalog { get; }
        internal JObject Configuration { get; }
        public int MerchantMaxShowCount { get; }
        public OfflineCookingItemSources(string json)
        {
            Catalog = OfflineItemSourceCatalog.Parse(json);
            var data = Configuration = JObject.Parse(json);
            MerchantMaxShowCount = (int)data["NationShopItemSourceMaxShowCount"];
            foreach (var item in data["Items"]) {
                var entries = Catalog.GetSources((int)item["ItemId"]);
                int index = 0;
                foreach (var row in item["Sources"]) {
                    var entry = entries[index++];
                    if (entry.Type == ItemSourceType.NationShop) merchants.Add(entry, new Merchant(row));
                }
            }
        }
        public static OfflineCookingItemSources LoadDefault() => new OfflineCookingItemSources(
            Resources.Load<TextAsset>("Cooking/cooking-item-sources-current")?.text
                ?? throw new InvalidOperationException("Complete original cooking item sources are unavailable."));
        public Merchant GetMerchant(OfflineItemSourceCatalog.Entry entry) => merchants.TryGetValue(entry, out var merchant) ? merchant
            : throw new ArgumentException("Use this catalog's exact original merchant source row.", nameof(entry));
    }
}
