using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.ItemSources;

namespace Zjcs.Offline.Progression
{
    // A bounded current configuration closure. Queries read the latest committed
    // profile; they never infer visibility from exploration or write a save.
    public sealed class OfflineItemSourceMapTables : IItemSourceMapTables, IItemSourceRewardTables, IItemSourceMapPlayer
    {
        readonly Dictionary<int, JObject> maps;
        readonly Dictionary<int, int> mapOrders;
        readonly HashSet<int> verifiedItems;
        readonly Dictionary<int, int[]> regions;
        readonly Dictionary<(int map, int area), ItemSourceRegionInfo> areas;
        readonly Dictionary<int, ItemSourceMapLocationData> locations;
        readonly Dictionary<int, ItemSourceRewardRule> rewards;
        readonly Dictionary<int, ItemSourceRewardItem> items;
        readonly Dictionary<int, JObject> packages;
        readonly Func<OfflineMainlineSave> save;
        readonly Func<ItemSourceFunctionType, int, bool> limited;
        readonly Action<string> report;
        readonly ItemSourceRewardProbabilities probabilities;
        readonly ItemSourceMapQueries queries;
        public IReadOnlyList<int> MapIds { get; }
        public IReadOnlyList<int> LocationItemIds { get; }

        public static OfflineItemSourceMapTables LoadWorkbench(Func<OfflineMainlineSave> save,
            Func<ItemSourceFunctionType, int, bool> limited, Action<string> report)
        {
            var resource = Resources.Load<TextAsset>("Treasure/workbench-map-sources");
            if (!resource) throw new InvalidOperationException("Original workbench map-source configuration is absent.");
            return new OfflineItemSourceMapTables(resource.text, save, limited, report);
        }

        public OfflineItemSourceMapTables(string json, Func<OfflineMainlineSave> save,
            Func<ItemSourceFunctionType, int, bool> limited, Action<string> report)
        {
            this.save = save ?? throw new ArgumentNullException(nameof(save));
            this.limited = limited ?? throw new ArgumentNullException(nameof(limited));
            this.report = report ?? throw new ArgumentNullException(nameof(report));
            var data = JObject.Parse(json);
            if (string.IsNullOrEmpty(data.Value<string>("Manifest"))) throw new FormatException("Wrong original map-source input.");
            maps = data["Maps"].Cast<JObject>().ToDictionary(row => row.Value<int>("ClassId"));
            mapOrders = data["MapOrders"].ToDictionary(row => row.Value<int>("ClassId"), row => row.Value<int>("Order"));
            verifiedItems = new HashSet<int>(data["VerifiedItemIds"].Values<int>());
            foreach (var row in maps.Values)
            {
                var condition = row["AccessibleCondition"];
                if (condition.Type != JTokenType.Null && (condition.Value<string>("_type") != "MapWorldActivedCondition"
                    || condition.Value<int>("MapClassId") != row.Value<int>("ClassId")))
                    throw new FormatException("Bind the original source map accessibility condition.");
            }
            var rawRegions = data["Regions"].Cast<JObject>().ToArray();
            regions = rawRegions.GroupBy(row => row.Value<int>("ClassId"))
                .ToDictionary(group => group.Key, group => group.Select(row => row.Value<int>("Region")).OrderBy(id => id).ToArray());
            foreach (int map in maps.Keys)
                if (!regions.TryGetValue(map, out var list) || list.Length == 0 || !list.SequenceEqual(Enumerable.Range(0, list.Length)))
                    throw new FormatException("Original source map regions must have complete contiguous coverage.");
            areas = new Dictionary<(int, int), ItemSourceRegionInfo>();
            foreach (var row in rawRegions)
            {
                var region = new ItemSourceRegionInfo { ClassId = row.Value<int>("ClassId"), Region = row.Value<int>("Region"), Order = row.Value<int>("Order") };
                if (!maps.ContainsKey(region.ClassId)) throw new FormatException("Source region has no original map.");
                foreach (int area in row["Areas"].Values<int>()) areas.Add((region.ClassId, area), region);
            }
            locations = data["Locations"].ToDictionary(row => row.Value<int>("ItemId"), row => row["Data"].ToObject<ItemSourceMapLocationData>());
            rewards = new Dictionary<int, ItemSourceRewardRule>();
            foreach (var row in data["Rewards"])
            {
                if (row.Value<int>("Order") != -1 || row["Condition"].Type != JTokenType.Null)
                    throw new FormatException("Bind original conditional reward selection before extending this closure.");
                rewards.Add(row.Value<int>("Id"), row.ToObject<ItemSourceRewardRule>());
            }
            items = data["Items"].ToObject<ItemSourceRewardItem[]>().ToDictionary(row => row.ClassId);
            packages = data["Packages"].Cast<JObject>().ToDictionary(row => row.Value<int>("Id"));
            foreach (var row in packages.Values)
                if (row["RandomItemRangeSelector"].Type != JTokenType.Null || row["IdList"].Count() == 0
                    || (row["WeightOfIdList"].Count() != 0 && row["WeightOfIdList"].Count() != row["IdList"].Count()))
                    throw new FormatException("Bind the original range-selector/type-filter package branch.");
            foreach (var location in locations.Values)
            {
                foreach (var area in location.AreaDatas)
                    if (!maps.ContainsKey(area.MapClassId) || area.Areas.Any(id => !areas.ContainsKey((area.MapClassId, id))))
                        throw new FormatException("Original source location is outside its map/area closure.");
                if (location.RuleIds.Any(id => !rewards.ContainsKey(id))) throw new FormatException("Original source reward rule is absent.");
            }
            foreach (var row in rewards.Values)
                foreach (int id in row.IdList)
                    if (!items.ContainsKey(id) || (items[id].ItemType == 110 && !packages.ContainsKey(id)))
                        throw new FormatException("Original source reward item/package is absent.");
            foreach (var row in packages.Values)
                if (row["IdList"].Values<int>().Any(id => !items.ContainsKey(id))) throw new FormatException("Original package item is absent.");
            MapIds = Array.AsReadOnly(maps.Keys.ToArray());
            LocationItemIds = Array.AsReadOnly(locations.Keys.ToArray());
            probabilities = new ItemSourceRewardProbabilities(this);
            queries = new ItemSourceMapQueries(this, this);
        }

        public IReadOnlyList<int> RegionIds(int map) => Array.AsReadOnly(regions[map]);
        public bool IsMapAccessible(int map)
        {
            var condition = maps[map]["AccessibleCondition"];
            return condition.Type == JTokenType.Null || save().World.Maps.Any(row => row.MapClassId == condition.Value<int>("MapClassId"));
        }
        public bool IsFunctionLimit(ItemSourceFunctionType type, int key = 0) => limited(type, key);
        public bool TryGetMapRegionVisibilityList(int map, out List<ItemSourceMapRegionStatus> visibility)
        {
            var state = save();
            var visited = state.World.Maps.SingleOrDefault(row => row.MapClassId == map);
            visibility = null;
            if (visited == null) return false;
            if (!visited.Regions.Select(row => row.Region).OrderBy(id => id).SequenceEqual(regions[map]))
                throw new InvalidDataException("Saved region coverage differs from the original source map.");
            var initial = maps[map].Value<bool>("IsDefaultPublicMap") ? ItemSourceMapRegionStatus.Public : ItemSourceMapRegionStatus.Private;
            visibility = Enumerable.Repeat(initial, regions[map].Length).ToList();
            foreach (var activated in state.World.ActivatedGoddessRegions.Where(row => row.MapClassId == map))
            {
                if (activated.Region < 0 || activated.Region >= visibility.Count)
                    throw new InvalidDataException("Saved goddess activation is outside the original source map.");
                visibility[activated.Region] = ItemSourceMapRegionStatus.Public;
            }
            return true;
        }
        public ItemSourceMapLocationData GetLocationInfos(int item)
        {
            if (!verifiedItems.Contains(item)) throw new KeyNotFoundException("Bind original map locations before querying item " + item);
            return locations.TryGetValue(item, out var row) ? row : null;
        }
        public int MapCompareToAndReturnOrder(int currentMap, int currentOrder, int targetMap, out int targetOrder)
        {
            targetOrder = -1;
            if (!mapOrders.TryGetValue(targetMap, out int order)) return currentMap.CompareTo(targetMap);
            targetOrder = order;
            return currentOrder.CompareTo(targetOrder);
        }
        public ItemSourceRegionInfo GetByArea(int map, int area)
        {
            if (!maps.ContainsKey(map)) throw new KeyNotFoundException("Bind original regions before querying map " + map);
            return areas.TryGetValue((map, area), out var row) ? row : null;
        }
        public IEnumerable<KeyValuePair<int, double>> GetRewardItemsAndProbabilities(int rule, ItemSourceRewardDataHub hub)
            => probabilities.GetRewardItemsAndProbabilities(rule, hub).Select(row => new KeyValuePair<int, double>(row.Item1, row.Item2));
        public ItemSourceRewardRule Get(int rule, ItemSourceRewardDataHub hub) => rewards[rule];
        public ItemSourceRewardItem GetItem(int item) => items[item];
        public ItemSourceRewardSelector<ItemSourceRewardItem> GetItemListByPackage(int package, ItemSourceRewardDataHub hub)
        {
            var row = packages[package];
            var ids = row["IdList"].Values<int>().ToArray();
            var weights = row["WeightOfIdList"].Values<int>().ToArray();
            var originalWeights = new Dictionary<ItemSourceRewardItem, int>();
            for (int index = 0; index < ids.Length; index++)
                originalWeights.Add(GetItem(ids[index]), weights.Length == 0 ? 100 : weights[index]);
            var result = new ItemSourceRewardSelector<ItemSourceRewardItem>(ReportError);
            foreach (var pair in originalWeights) result.Add(pair.Key, pair.Value);
            return result;
        }
        public bool TryFindItemMapAndAreaInfo(List<ItemSourceMapAreaData> data, out (int mapClassId, List<int> areaList) result)
            => queries.TryFindItemMapAndAreaInfo(data, out result);
        public bool CanGetItemFromMapLocation(ItemSourceMapLocationData data) => queries.CanGetItemFromMapLocation(data);
        public void ReportError(string method) => report(method);
    }
}
