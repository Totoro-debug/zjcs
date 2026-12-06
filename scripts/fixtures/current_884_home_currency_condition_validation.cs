using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Official.HomeConditions;
using Zjcs.Official.Partners;
using Zjcs.Offline.HomeUI;

namespace UnityEngine
{
    public class Object { }
    public class ScriptableObject : Object { }
    public class TextAsset : Object { public string text; }
    public static class Resources { public static T Load<T>(string path) where T : Object => null; }
}

public static class CurrentHomeCurrencyConditionValidation
{
    private sealed class Player : IHomeConditionPlayer
    {
        public int BaseLevel { get; set; }
        public int SubRank => 0;
        public bool Map;
        public long GetItemAmount(int id) => 0;
        public bool IsMapAccessible(int id) => id == 11 && Map;
        public bool RegionIsActived(int id, int region) => false;
        public bool HasNpc(int id) => false;
        public int GetHighestUnlockedProfessionRank() => 0;
        public IEnumerable<HomeConditionItem> GetInventoryItems() => Enumerable.Empty<HomeConditionItem>();
        public int GetStoryCount(string key) => 0;
        public bool IsAnyGoddessActived() => false;
        public int GetStageCount(int id) => 0;
    }

    public static int Main(string[] args)
    {
        try
        {
            var catalog = new OfficialCurrentHomeRuleAssetCatalog {
                configuration = new UnityEngine.TextAsset { text = File.ReadAllText(args[0]) } };
            var partner = new PartnerConditionRules(name => name == "conditions"
                ? catalog.Rows("conditions") : Enumerable.Empty<Dictionary<string, object>>());
            var rules = catalog.CreateConditions(partner);
            var rows = (JArray)JObject.Parse(File.ReadAllText(args[1]))["tables"]["quick_buy"];
            foreach (int id in new[] { 1, 100, 101, 102, 103 })
            {
                var condition = (JObject)rows.Single(row => (int)row["ItemId"] == id)["Condition"];
                var node = OfficialCurrentHomeRuleAssetCatalog.ParseCondition(condition);
                foreach (int level in new[] { 9, 10 })
                    foreach (bool map in new[] { false, true })
                    {
                        bool actual = rules.IsMet(node, new Player { BaseLevel = level, Map = map });
                        if (actual != (level >= 10 && map))
                            throw new InvalidOperationException($"Item {id}, level {level}, map {map}: {actual}");
                    }
            }
            Console.WriteLine("CURRENT_HOME_CURRENCY_CONDITIONS_PASSED: five current rows, four level/map combinations each");
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}
