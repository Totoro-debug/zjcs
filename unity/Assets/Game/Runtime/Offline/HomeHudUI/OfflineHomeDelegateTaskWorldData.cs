using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Original public-monster distribution and map/area/region identities only.
    // No availability is inferred from level, map progress, or owned materials.
    public sealed class OfflineHomeDelegateTaskWorldData
    {
        readonly Dictionary<int, bool> publicDefaults;
        readonly Dictionary<int, int> mapOrders;
        readonly Dictionary<int, int[]> regionIds;
        readonly Dictionary<(int map, int area), int> areaRegions = new Dictionary<(int, int), int>();
        readonly Dictionary<int, (int map, int[] areas)[]> monsters;

        public OfflineHomeDelegateTaskWorldData(string json)
        {
            var data = JObject.Parse(json ?? throw new ArgumentNullException(nameof(json)));
            if (string.IsNullOrEmpty((string)data["manifest"])) throw new FormatException("Review the original delegate world source.");
            publicDefaults = ((JArray)data["worldMaps"]).Cast<JObject>().ToDictionary(row => (int)row["ClassId"], row => (bool)row["IsDefaultPublicMap"]);
            mapOrders = ((JArray)data["worldMaps"]).Cast<JObject>().ToDictionary(row => (int)row["ClassId"], row => (int)row["Order"]);
            var regions = ((JArray)data["worldRegions"]).Cast<JObject>().ToArray();
            if (regions.GroupBy(row => ((int)row["ClassId"], (int)row["Region"])).Any(group => group.Count() != 1))
                throw new FormatException("Duplicate original map-region identity.");
            regionIds = regions.GroupBy(row => (int)row["ClassId"]).ToDictionary(group => group.Key,
                group => group.Select(row => (int)row["Region"]).OrderBy(value => value).ToArray());
            foreach (var row in regions)
                foreach (int area in row["Areas"].Values<int>())
                    areaRegions.Add(((int)row["ClassId"], area), (int)row["Region"]);
            monsters = ((JArray)data["monsterAreas"]).Cast<JObject>().ToDictionary(row => (int)row["MonsterId"],
                row => ((JArray)row["Maps"]).Cast<JObject>().Select(map => ((int)map["MapClassId"], map["Areas"].Values<int>().ToArray())).ToArray());
        }

        public IReadOnlyList<int> RegionIds(int mapClassId) => Array.AsReadOnly((int[])regionIds[mapClassId].Clone());
        public bool IsDefaultPublicMap(int mapClassId) => publicDefaults[mapClassId];
        public int MapOrder(int mapClassId) => mapOrders[mapClassId];
        public int AreaToRegion(int mapClassId, int area) => areaRegions.TryGetValue((mapClassId, area), out int region) ? region : -1;
        public bool IsPublicRegion(OfflineWorldProgress world, int mapClassId, int region)
        {
            if (world == null) throw new ArgumentNullException(nameof(world));
            var map = world.Maps.FirstOrDefault(value => value.MapClassId == mapClassId);
            if (region < 0 || map == null || region >= map.Regions.Count) return false;
            if (!regionIds.TryGetValue(mapClassId, out var ids) || !publicDefaults.TryGetValue(mapClassId, out bool defaultPublic))
                throw new NotSupportedException("Bind the original map-part status owner for map " + mapClassId);
            return OfflineWorldRegionVisibility.IsPublic(world, mapClassId, region, ids, defaultPublic);
        }

        public bool CanFightMonster(int monsterId, Func<int, int, bool> regionActive)
        {
            if (regionActive == null) throw new ArgumentNullException(nameof(regionActive));
            if (!monsters.TryGetValue(monsterId, out var locations)) return false;
            foreach (var map in locations)
                foreach (int area in map.areas) {
                    int region = AreaToRegion(map.map, area);
                    if (region >= 0 && regionActive(map.map, region)) return true;
                }
            return false;
        }

        public OfflineHomeDelegateTaskConditionContext CreateContext(OfflineMainlineSave save,
            Func<OfflinePlayerProgress, int> baseLevel, Func<int, bool> canGetItem)
        {
            if (save == null) throw new ArgumentNullException(nameof(save));
            if (baseLevel == null) throw new ArgumentNullException(nameof(baseLevel));
            if (canGetItem == null) throw new ArgumentNullException(nameof(canGetItem));
            return new OfflineHomeDelegateTaskConditionContext {
                Level = () => baseLevel(save.Player),
                ItemCount = id => save.Player.Inventory.Where(item => item.ItemId == id).Sum(item => item.Count),
                NpcFriendshipLevel = id => save.Player.CharacterProperties.NpcFriendships.FirstOrDefault(npc => npc.NpcClassId == id)?.Level ?? 0,
                RegionActive = (map, region) => IsPublicRegion(save.World, map, region),
                CanFightMonster = id => CanFightMonster(id, (map, region) => IsPublicRegion(save.World, map, region)),
                CanGetItem = canGetItem
            };
        }
    }
}
