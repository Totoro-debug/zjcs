using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Scope: all CanGetItems operands in the selected delegate definitions.
    // The extractor checks every original agent, including excluded trading.
    public sealed class OfflineHomeDelegateTaskMaterialSources
    {
        sealed class Location { public int Map; public int[] Areas; }
        sealed class Source { public Location[] Locations; public int[] Rules; }
        readonly Dictionary<int, Source> sources;
        readonly Dictionary<int, JObject> rewards;
        readonly OfflineHomeDelegateTaskWorldData world;
        readonly string homeRuleHash;
        public int MapFunctionType { get; }

        public OfflineHomeDelegateTaskMaterialSources(string json, OfflineHomeDelegateTaskWorldData world)
        {
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            var data = JObject.Parse(json ?? throw new ArgumentNullException(nameof(json)));
            if (string.IsNullOrEmpty((string)data["manifest"])
                || !data["offlineExcludedSources"].Values<string>().SequenceEqual(new[] { "TradingPost" }))
                throw new FormatException("Review the selected delegate material-source policy.");
            MapFunctionType = (int)data["mapFunctionType"];
            homeRuleHash = (string)data["homeRuleSha256"];
            sources = new Dictionary<int, Source>();
            foreach (var row in ((JArray)data["items"]).Cast<JObject>()) {
                if (((JArray)row["NationSources"]).Count != 0 || ((int)row["ItemType"] != 108 && (int)row["ItemType"] != 324))
                    throw new NotSupportedException("Migrate newly applicable delegate item sources: " + row["ClassId"]);
                var location = (JObject)row["MapLocation"];
                var maps = ((JArray)location["AreaDatas"]).Cast<JObject>().Select(map => new Location {
                    Map = (int)map["MapClassId"], Areas = map["Areas"].Values<int>().ToArray()
                }).ToArray();
                foreach (var map in maps) {
                    world.MapOrder(map.Map);
                    if (map.Areas.Any(area => world.AreaToRegion(map.Map, area) < 0))
                        throw new FormatException("An original material source area has no region binding.");
                }
                sources.Add((int)row["ClassId"], new Source { Locations = maps,
                    Rules = (location["RuleIds"] as JArray)?.Values<int>().ToArray() });
            }
            rewards = ((JArray)data["rewardRules"]).Cast<JObject>().ToDictionary(row => (int)row["Id"]);
            foreach (var row in rewards.Values)
                if (row["Condition"].Type != JTokenType.Null || (int)row["Order"] != -1
                    || ((JArray)row["IdList"]).Count != ((JArray)row["WeightList"]).Count)
                    throw new NotSupportedException("Review conditional or expanded material reward eligibility.");
        }

        public void VerifyHomeRules(string json)
        {
            if (json == null) throw new ArgumentNullException(nameof(json));
            using (var hash = SHA256.Create())
                if (BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(json))).Replace("-", "").ToLowerInvariant() != homeRuleHash)
                    throw new FormatException("The delegate material source and original home rule inputs differ.");
        }

        public bool CanGet(int itemId, OfflineMainlineSave save, Func<int, bool> mapLimited)
        {
            if (save == null) throw new ArgumentNullException(nameof(save));
            if (mapLimited == null) throw new ArgumentNullException(nameof(mapLimited));
            if (!sources.TryGetValue(itemId, out var source))
                throw new NotSupportedException("Bind the original source owner for item " + itemId);
            bool found = false;
            int selected = -1, currentOrder = 0, targetOrder = 0;
            foreach (var location in source.Locations) {
                // Preserve TryGetMaxMapClassId's original initial order and
                // out-parameter updates, including its empty-area early break.
                if (found) {
                    targetOrder = world.MapOrder(location.Map);
                    if (currentOrder.CompareTo(targetOrder) >= 0) continue;
                }
                if (!save.Player.UnlockedMapClassIds.Contains(location.Map) || mapLimited(location.Map)) continue;
                var visited = save.World.Maps.FirstOrDefault(map => map.MapClassId == location.Map);
                if (visited == null || !visited.Regions.Any(region => world.IsPublicRegion(save.World, location.Map, region.Region))) continue;
                if (location.Areas.Length == 0) {
                    currentOrder = targetOrder; selected = location.Map; found = true;
                    break;
                }
                foreach (int area in location.Areas)
                    if (world.IsPublicRegion(save.World, location.Map, world.AreaToRegion(location.Map, area))) {
                        currentOrder = targetOrder; selected = location.Map; found = true;
                        break;
                    }
            }
            if (!found || selected < 0 || !save.Player.UnlockedMapClassIds.Contains(selected) || mapLimited(selected)) return false;
            if (source.Rules == null || source.Rules.Length == 0) return false;
            foreach (int id in source.Rules) {
                var rule = rewards[id];
                int targetWeight = 0;
                double total = 0;
                var ids = rule["IdList"].Values<int>().ToArray();
                var weights = rule["WeightList"].Values<int>().ToArray();
                for (int index = 0; index < ids.Length; index++) {
                    if (ids[index] == itemId) targetWeight = unchecked(targetWeight + weights[index]);
                    total += weights[index];
                }
                // GetRewardItemsAndProbabilities uses weights, not Percent,
                // rolled quantities, inventory balances, or purchase stocks.
                if (total > 0 && (double)targetWeight / total > 0) return true;
            }
            return false;
        }
    }
}
