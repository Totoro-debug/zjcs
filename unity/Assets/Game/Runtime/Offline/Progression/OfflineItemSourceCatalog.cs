using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.ItemSources;

namespace Zjcs.Offline.Progression
{
    // Complete selected-item projection of the original source generators. Limits and navigation remain live scene services.
    public sealed class OfflineItemSourceCatalog
    {
        public sealed class DropRegion
        {
            public int MapClassId { get; }
            public int Region { get; }
            public string NameKey => "region_" + MapClassId + "_" + Region;
            internal DropRegion(int map, int region) { MapClassId = map; Region = region; }
        }
        public sealed class Entry
        {
            public int ItemId { get; }
            public ItemSourceType Type { get; }
            public string Parameter { get; }
            public int BlockCondition { get; }
            public int Element { get; }
            internal Entry(int itemId, JObject row)
            {
                ItemId = row.Value<int>("ItemId");
                Type = (ItemSourceType)row.Value<int>("Type");
                Parameter = row.Value<string>("Parameter") ?? string.Empty;
                BlockCondition = row.Value<int?>("BlockCondition") ?? 0;
                Element = row.Value<int?>("Element") ?? 0;
                if (ItemId != itemId || !Enum.IsDefined(typeof(ItemSourceType), Type) || BlockCondition < 0)
                    throw new FormatException("Invalid original item source record.");
            }
        }

        private readonly Dictionary<int, IReadOnlyList<Entry>> sources = new Dictionary<int, IReadOnlyList<Entry>>();
        private readonly Dictionary<int,DropRegion> drops = new Dictionary<int,DropRegion>();
        public string Manifest { get; }
        public IReadOnlyList<int> ItemIds { get; }
        public IReadOnlyDictionary<string,string> Texts { get; }

        public static OfflineItemSourceCatalog LoadTreasures()
        {
            var resource = Resources.Load<TextAsset>("Treasure/treasure-item-sources");
            if (!resource) throw new InvalidOperationException("Original treasure item sources are absent.");
            return Parse(resource.text);
        }
        public static OfflineItemSourceCatalog Parse(string json)
        {
            var data = JObject.Parse(json);
            if (string.IsNullOrEmpty(data.Value<string>("Manifest")) || !(data["Items"] is JArray rows)
                || !(data["Texts"] is JObject texts) || !(data["Regions"] is JArray regions))
                throw new FormatException("Invalid original item source configuration.");
            return new OfflineItemSourceCatalog(data.Value<string>("Manifest"), rows, texts, regions);
        }
        private OfflineItemSourceCatalog(string manifest, JArray rows, JObject texts, JArray regions)
        {
            Manifest = manifest;
            Texts = new ReadOnlyDictionary<string,string>(texts.Properties().ToDictionary(row=>row.Name,row=>(string)row.Value));
            foreach (var row in rows)
            {
                int item = row.Value<int>("ItemId");
                if (item <= 0 || !(row["Sources"] is JArray entries))
                    throw new FormatException("Invalid original source item identity.");
                sources.Add(item, Array.AsReadOnly(entries.Cast<JObject>().Select(entry => new Entry(item, entry)).ToArray()));
            }
            ItemIds = Array.AsReadOnly(sources.Keys.ToArray());
            // Original double-key parser visits maps in first-seen order, then each map's regions; last matching drop wins.
            foreach (var map in regions.GroupBy(row=>row.Value<int>("ClassId")))
                foreach (var row in map) {
                    var region = new DropRegion(map.Key,row.Value<int>("Region"));
                    foreach (int item in row["DropItems"].Values<int>()) drops[item] = region;
                }
        }
        public bool ContainsItem(int itemId) => sources.ContainsKey(itemId);
        public DropRegion GetDropRegion(int itemId) => drops.TryGetValue(itemId,out var region) ? region : null;
        public IReadOnlyList<Entry> GetSources(int itemId)
        {
            if (!sources.TryGetValue(itemId, out var result))
                throw new KeyNotFoundException("Original item sources have not been migrated for item " + itemId);
            return result;
        }
    }
}
