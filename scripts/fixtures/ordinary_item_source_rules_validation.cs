using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using P = Zjcs.Official.ItemSources;
using O = OrdinarySourceRuleOriginal;

namespace Zjcs.Validation.OrdinarySources
{
    public sealed class AreaSpec { public int Map; public int[] Areas; }
    public sealed class LocationSpec { public AreaSpec[] Areas; public int[] Rules; }
    public sealed class Config
    {
        public string Kind = "QuickBuy";
        public int Item = 41400, Safe = 37;
        public bool CanGet, QuickExists = true, QuickCondition = true, Met = true, AgentExists = true,
            ParamExists = true, ForeignKey, OwnFurniture = true, FunctionExists = true, FunctionCondition = true,
            DescriptionThrows, FurnitureThrows, FurnitureExists = true, AccessSecondFalse, MapLimitSecond,
            ThrowAfterReward, SecondRules, NullLocations;
        public string Param = "4", Description = "original unlock description";
        public int DungeonLevel = 1;
        public Dictionary<int, long> Materials = new Dictionary<int, long> { { 730, 6 }, { 41400, 5 } };
        public readonly HashSet<int> Unobtainable = new HashSet<int>();
        public readonly HashSet<(int type, int key)> Limits = new HashSet<(int, int)>();
        public readonly HashSet<int> ClosedMaps = new HashSet<int>();
        public readonly Dictionary<int, int[]> Visible = new Dictionary<int, int[]>();
        public readonly Dictionary<(int map, int area), int> Regions = new Dictionary<(int, int), int>();
        public readonly Dictionary<int, int> Orders = new Dictionary<int, int>();
        public readonly Dictionary<int, KeyValuePair<int, double>[]> Rewards = new Dictionary<int, KeyValuePair<int, double>[]>();
        public int[] AlternateRules;
        public LocationSpec Locations = new LocationSpec { Areas = Array.Empty<AreaSpec>(), Rules = new[] { 601 } };
    }
    // Storage and external-query test boundary shared by two independent runs.
    // It contains no source-handler decision or availability implementation.
    public sealed class Backend
    {
        public readonly Config Config;
        public readonly List<string> Trace = new List<string>();
        readonly Dictionary<int, int> accesses = new Dictionary<int, int>();
        readonly Dictionary<(int, int), int> functions = new Dictionary<(int, int), int>();
        int locations;
        public Backend(Config config) { Config = config; }
        public int Level() { Trace.Add("level"); return 53; }
        public int SubRank() { Trace.Add("subrank"); return 710; }
        public bool HasItem(int id, long count) { Trace.Add("has:" + id + ":" + count); return Config.OwnFurniture; }
        public bool QuickBuy(int id) { Trace.Add("quick:" + id); return Config.QuickExists; }
        public bool ConditionMet() { Trace.Add("condition"); return Config.Met; }
        public string Description() { Trace.Add("description"); if (Config.DescriptionThrows) throw new InvalidOperationException("description"); return Config.Description; }
        public bool Agent(int type) { Trace.Add("agent:" + type); return Config.AgentExists; }
        public bool Parameter(int id, int type, bool identity, out string value) {
            Trace.Add("parameter:" + id + ":" + type + ":" + identity);
            value = Config.Param; return Config.ParamExists && identity;
        }
        public bool Function(int type, int key) {
            Trace.Add("function:" + type + ":" + key);
            var pair = (type, key); functions.TryGetValue(pair, out int count); functions[pair] = count + 1;
            return Config.Limits.Contains(pair) || Config.MapLimitSecond && type == (int)O.FunctionType.Map && count > 0;
        }
        public bool FunctionInfo(int type, int key) { Trace.Add("function-info:" + type + ":" + key); return Config.FunctionExists; }
        public bool Furniture(int id) { Trace.Add("furniture:" + id); if (Config.FurnitureThrows) throw new InvalidOperationException("furniture"); return Config.FurnitureExists; }
        public int Dungeon(int type, out int stage) { Trace.Add("dungeon:" + type); stage = 31007; return Config.DungeonLevel; }
        public Dictionary<int, long> Materials(int item, long count) { Trace.Add("materials:" + item + ":" + count); return Config.Materials; }
        public bool CanGet(int id, int safe) { Trace.Add("can-get:" + id + ":" + safe); return !Config.Unobtainable.Contains(id); }
        public LocationSpec Locations(int item) {
            Trace.Add("locations:" + item); locations++;
            if (Config.NullLocations) return null;
            return new LocationSpec { Areas = Config.Locations.Areas,
                Rules = Config.SecondRules && locations > 1 ? Config.AlternateRules : Config.Locations.Rules };
        }
        public bool Access(int map) {
            Trace.Add("access:" + map); accesses.TryGetValue(map, out int count); accesses[map] = count + 1;
            return !Config.ClosedMaps.Contains(map) && !(Config.AccessSecondFalse && count > 0);
        }
        public bool Visibility(int map, out int[] result) { Trace.Add("visibility:" + map); return Config.Visible.TryGetValue(map, out result); }
        public int Compare(int current, int currentOrder, int target, out int targetOrder) {
            targetOrder = Config.Orders.TryGetValue(target, out int order) ? order : target;
            int currentValue = currentOrder != 0 ? currentOrder : Config.Orders.TryGetValue(current, out int value) ? value : current;
            Trace.Add("compare:" + current + ":" + currentOrder + ":" + target + ":" + targetOrder);
            return currentValue.CompareTo(targetOrder);
        }
        public int Region(int map, int area) { Trace.Add("region:" + map + ":" + area); return Config.Regions[(map, area)]; }
        public IEnumerable<KeyValuePair<int, double>> Rewards(int rule, IReadOnlyDictionary<int, long> hub) {
            Trace.Add("rewards:" + rule + ":" + hub[(int)O.ConditionDataType.PlayerLevel] + ":" + hub[(int)O.ConditionDataType.PlayerSubRank] + ":" + hub[(int)O.ConditionDataType.PlayerMapClassId]);
            if (!Config.Rewards.TryGetValue(rule, out var values)) yield break;
            foreach (var value in values) {
                Trace.Add("reward-item:" + value.Key + ":" + value.Value.ToString("R", CultureInfo.InvariantCulture));
                yield return value;
                if (Config.ThrowAfterReward) throw new InvalidOperationException("unneeded reward enumeration");
            }
        }
        public void Error(string method) => Trace.Add("error:" + method);
    }
    sealed class Player : P.IItemSourceOrdinaryPlayer
    {
        readonly Backend backend; public Player(Backend backend) { this.backend = backend; }
        public int Level => backend.Level(); public int SubRank => backend.SubRank();
        public bool HasItem(int id, long count) => backend.HasItem(id, count);
        public bool IsFunctionLimit(P.ItemSourceFunctionType type, int key = 0) => backend.Function((int)type, key);
        public bool IsMapAccessible(int map) => backend.Access(map);
        public bool TryGetMapRegionVisibilityList(int map, out List<P.ItemSourceMapRegionStatus> values) {
            bool result = backend.Visibility(map, out var raw); values = raw?.Select(value => (P.ItemSourceMapRegionStatus)value).ToList(); return result;
        }
        public bool RegionIsActived(int map, int region) => throw new InvalidOperationException("Unrelated source query");
        public bool IsArenaFunctionLimited => throw new InvalidOperationException("Unrelated source query");
        public int ArenaAwardSeasonId => throw new InvalidOperationException("Unrelated source query");
    }
    sealed class Condition : P.IItemSourceDescribedCondition
    {
        readonly Backend backend; public Condition(Backend backend) { this.backend = backend; }
        public bool IsMet(P.IItemSourcePlayer player) => backend.ConditionMet();
        public string GetUnLockDesc(P.IItemSourcePlayer player) => backend.Description();
    }
    sealed class Tables : P.IItemSourceOrdinaryTables, P.IItemSourceConfigAgent, P.IItemSourceMapTables
    {
        readonly Backend backend; public object Canonical;
        public Tables(Backend backend) { this.backend = backend; }
        public int BagualuItemId => 4015;
        public P.ItemSourceQuickBuyInfo GetQuickBuy(int id) => backend.QuickBuy(id)
            ? new P.ItemSourceQuickBuyInfo { Condition = backend.Config.QuickCondition ? new Condition(backend) : null } : null;
        public bool TryGetConfigAgent(P.ItemSourceType type, out P.IItemSourceConfigAgent agent) {
            bool result = backend.Agent((int)type); agent = result ? this : null; return result;
        }
        public bool TryGetSourceParam(P.ItemSourceData data, out string value) => backend.Parameter(data.ItemId, (int)data.SourceType, ReferenceEquals(Canonical, data), out value);
        public P.ItemSourceFunctionLimitInfo GetFunctionLimit(P.ItemSourceFunctionType type, int key = 0) => backend.FunctionInfo((int)type, key)
            ? new P.ItemSourceFunctionLimitInfo { Condition = backend.Config.FunctionCondition ? new Condition(backend) : null } : null;
        public P.ItemSourceFurnitureInfo GetFurniture(int id) => backend.Furniture(id) ? new P.ItemSourceFurnitureInfo { ClassId = id } : null;
        public int GetUnlockDungeonHighestLevel(P.IItemSourcePlayer player, P.ItemSourceMaterialDungeonType type, out int stage) => backend.Dungeon((int)type, out stage);
        public Dictionary<int, long> GetMergeMaterials(int id, long count) => backend.Materials(id, count);
        public bool CanGetItem(int id, P.IItemSourcePlayer player, int safe) => backend.CanGet(id, safe);
        public P.IItemSourceMapTables Maps => this;
        public P.ItemSourceMapLocationData GetLocationInfos(int id) {
            var data = backend.Locations(id);
            return data == null ? null : new P.ItemSourceMapLocationData { AreaDatas = data.Areas?.Select(row =>
                new P.ItemSourceMapAreaData { MapClassId = row.Map, Areas = row.Areas?.ToList() }).ToList(), RuleIds = data.Rules?.ToList() };
        }
        public int MapCompareToAndReturnOrder(int current, int order, int target, out int targetOrder) => backend.Compare(current, order, target, out targetOrder);
        public P.ItemSourceRegionInfo GetByArea(int map, int area) => new P.ItemSourceRegionInfo { Region = backend.Region(map, area) };
        public IEnumerable<KeyValuePair<int, double>> GetRewardItemsAndProbabilities(int rule, P.ItemSourceRewardDataHub data)
            => backend.Rewards(rule, data.Values.ToDictionary(pair => (int)pair.Key, pair => pair.Value));
        public void ReportError(string method) => backend.Error(method);
        public int ChestGachaItemId => throw new InvalidOperationException("Unrelated source query");
        public P.ItemSourceRegionInfo GetRegionByDropItemId(int id) => throw new InvalidOperationException("Unrelated source query");
        public P.IItemSourceGachaTable Gachas => throw new InvalidOperationException("Unrelated source query");
        public P.ArenaSeasonLimitedTreasureInfoParser Arena => throw new InvalidOperationException("Unrelated source query");
    }
    public static class OrdinaryItemSourceRulesValidation
    {
        static int checks, cases;
        static void Require(bool value, string message) { checks++; if (!value) throw new InvalidOperationException(message); }
        static string Result(bool? result, int code, string description, object[] args, Exception error)
            => result + "/" + code + "/" + (description ?? "<null>") + "/" + (args == null ? "<null>" : args.Length.ToString()) + "/" + error?.GetType().Name;
        static void Compare(Config config)
        {
            cases++;
            var original = new Backend(config); var local = new Backend(config);
            var originalType = (O.ItemSourceType)Enum.Parse(typeof(O.ItemSourceType), config.Kind);
            var originalData = new O.ItemSourceData(config.Item, originalType);
            O.Parsers.Instance = new O.Parsers(original); O.Parsers.GameSettings = new O.Settings { BagualuItemId = 4015 };
            O.ItemSourceDataManager.Instance = new O.ItemSourceDataManager { Backend = original,
                Canonical = config.ForeignKey ? new O.ItemSourceData(config.Item, originalType) : originalData };
            O.MapUtils.Backend = O.Diagnostics.Backend = original;
            var originalHandler = (O.IItemSourceHandler)Activator.CreateInstance(typeof(O.ItemSourceHandler).Assembly.GetType("OrdinarySourceRuleOriginal.ItemSource" + config.Kind + "Handler", true));
            var originalReason = default(O.ItemSourceUnLockDescInfo); bool? originalResult = null; Exception originalError = null;
            try { originalResult = config.CanGet ? originalHandler.CanGet(originalData, new O.Player(original), config.Safe)
                : originalHandler.IsSourceLimited(originalData, new O.Player(original), out originalReason); }
            catch (Exception error) { originalError = error; }
            var localType = (P.ItemSourceType)Enum.Parse(typeof(P.ItemSourceType), config.Kind);
            var localData = new P.ItemSourceData(config.Item, localType);
            var tables = new Tables(local) { Canonical = config.ForeignKey ? new P.ItemSourceData(config.Item, localType) : localData };
            var rules = new P.ItemSourceRules(tables);
            var localReason = default(P.ItemSourceUnLockDescInfo); bool? localResult = null; Exception localError = null;
            try { localResult = config.CanGet ? rules.CanGet(localData, new Player(local), config.Safe)
                : rules.IsSourceLimited(localData, new Player(local), out localReason); }
            catch (Exception error) { localError = error; }
            string expected = Result(originalResult, (int)originalReason.LimitCode, originalReason.UnLockDesc, originalReason.Args, originalError);
            string actual = Result(localResult, (int)localReason.LimitCode, localReason.UnLockDesc, localReason.Args, localError);
            Require(expected == actual, "Original result differs in case " + cases + "/" + config.Kind + ": " + expected + " != " + actual);
            Require(original.Trace.SequenceEqual(local.Trace), "Original query order differs in case " + cases + "/" + config.Kind + "\n" + string.Join("\n", original.Trace) + "\nLOCAL\n" + string.Join("\n", local.Trace));
        }
        static Config Map(params AreaSpec[] areas)
        {
            var config = new Config { Kind = "MapResource", Locations = new LocationSpec { Areas = areas, Rules = new[] { 601, 603 } } };
            foreach (var row in areas) {
                config.Visible[row.Map] = new[] { 0, 1, 2 };
                foreach (int area in row.Areas ?? Array.Empty<int>()) config.Regions[(row.Map, area)] = 2;
            }
            config.Rewards[601] = new[] { new KeyValuePair<int, double>(41400, 1) };
            return config;
        }
        static AreaSpec Area(int map, params int[] areas) => new AreaSpec { Map = map, Areas = areas };
        public static void Run()
        {
            string work = Environment.GetEnvironmentVariable("ZJCS_ORDINARY_SOURCE_RULES_OUTPUT");
            try {
                if (string.IsNullOrEmpty(work)) throw new InvalidOperationException("Use the isolated validation launcher.");
                foreach (string name in Enum.GetNames(typeof(P.ItemSourceFunctionType)))
                    Require((int)Enum.Parse(typeof(P.ItemSourceFunctionType), name) == (int)Enum.Parse(typeof(O.FunctionType), name), "Original function identity: " + name);
                foreach (string name in Enum.GetNames(typeof(P.ItemSourceConditionDataType)))
                    Require((int)Enum.Parse(typeof(P.ItemSourceConditionDataType), name) == (int)Enum.Parse(typeof(O.ConditionDataType), name), "Original reward context identity: " + name);
                foreach (string name in Enum.GetNames(typeof(P.ItemSourceMaterialDungeonType)))
                    Require((int)Enum.Parse(typeof(P.ItemSourceMaterialDungeonType), name) == (int)Enum.Parse(typeof(O.MaterialDungeonType), name), "Original dungeon identity: " + name);
                foreach (string name in Enum.GetNames(typeof(P.ItemSourceMapRegionStatus)))
                    Require((int)Enum.Parse(typeof(P.ItemSourceMapRegionStatus), name) == (int)Enum.Parse(typeof(O.MapRegionStatus), name), "Original visibility identity: " + name);
                foreach (bool exists in new[] { false, true }) foreach (bool condition in new[] { false, true }) foreach (bool met in new[] { false, true })
                    Compare(new Config { QuickExists = exists, QuickCondition = condition, Met = met });
                Compare(new Config { Met = false, DescriptionThrows = true }); Compare(new Config { Met = false, Description = null });
                foreach (string kind in new[] { "FurnitureHangUp", "NormalMaterial" })
                    foreach (bool agent in new[] { false, true }) foreach (bool param in new[] { false, true }) foreach (bool foreign in new[] { false, true })
                    foreach (string value in new[] { "4011", " 4 ", "-1", "", null, "invalid", "2147483648" })
                    foreach (int level in new[] { -1, 0, 1 }) Compare(new Config { Kind = kind, AgentExists = agent, ParamExists = param, ForeignKey = foreign,
                        Param = value, OwnFurniture = level > 0, DungeonLevel = level });
                foreach (string kind in new[] { "DelegateTask", "FantasyLadder", "ItemMerge" }) {
                    int type = kind == "DelegateTask" ? (int)O.FunctionType.Task : kind == "FantasyLadder" ? (int)O.FunctionType.DemonBattlefield : (int)O.FunctionType.ItemMerge;
                    int key = kind == "DelegateTask" ? 6 : kind == "ItemMerge" ? 41400 : 0;
                    foreach (bool limited in new[] { false, true }) foreach (bool exists in new[] { false, true })
                    foreach (bool condition in new[] { false, true }) foreach (bool throws in new[] { false, true }) {
                        var config = new Config { Kind = kind, FunctionExists = exists, FunctionCondition = condition, DescriptionThrows = throws };
                        if (limited) config.Limits.Add((type, key)); Compare(config);
                    }
                }
                foreach (bool furnace in new[] { false, true }) foreach (bool throws in new[] { false, true }) {
                    var config = new Config { Kind = "ItemMerge", FurnitureExists = furnace, FurnitureThrows = throws };
                    config.Limits.Add(((int)O.FunctionType.Bagualu, 0)); Compare(config);
                }
                foreach (int safe in new[] { int.MinValue, -1, 0, 37, int.MaxValue }) foreach (int shape in Enumerable.Range(0, 5)) {
                    var config = new Config { Kind = "ItemMerge", CanGet = true, Safe = safe };
                    if (shape == 0) config.Materials = null;
                    if (shape == 1) config.Materials.Clear();
                    if (shape == 2) config.Unobtainable.Add(730);
                    if (shape == 3) config.Unobtainable.Add(41400);
                    Compare(config);
                }
                Compare(new Config { Kind = "MapResource", NullLocations = true });
                Compare(new Config { Kind = "MapResource", Locations = new LocationSpec { Areas = null } });
                Compare(Map());
                foreach (double probability in new[] { double.NaN, double.NegativeInfinity, -1, -0.0, 0.0, double.Epsilon, 1, double.PositiveInfinity }) {
                    var config = Map(Area(11, 10), Area(13, 30));
                    config.Rewards[601] = new[] { new KeyValuePair<int, double>(9999, 1), new KeyValuePair<int, double>(41400, probability) };
                    Compare(config);
                }
                foreach (int shape in Enumerable.Range(0, 13)) {
                    var config = Map(Area(11, 10), Area(13, 30), Area(12, 20));
                    if (shape == 0) config.Locations.Rules = null;
                    if (shape == 1) config.Locations.Rules = Array.Empty<int>();
                    if (shape == 2) { config.SecondRules = true; config.AlternateRules = null; }
                    if (shape == 3) { config.AccessSecondFalse = true; }
                    if (shape == 4) { config.MapLimitSecond = true; }
                    if (shape == 5) config.Locations.Areas[0].Areas = Array.Empty<int>();
                    if (shape == 6) config.Visible[13] = null;
                    if (shape == 7) config.Visible.Remove(13);
                    if (shape == 8) config.Visible[13] = new[] { 0, 1, 1 };
                    if (shape == 9) config.Regions[(13, 30)] = 1;
                    if (shape == 10) config.Regions[(13, 30)] = 999;
                    if (shape == 11) config.ThrowAfterReward = true;
                    if (shape == 12) { config.Rewards[601] = Array.Empty<KeyValuePair<int, double>>(); config.Rewards[603] = new[] { new KeyValuePair<int, double>(41400, 1) }; }
                    Compare(config);
                }
                var random = new System.Random(911156995);
                for (int trial = 0; trial < 1200; trial++) {
                    var rows = Enumerable.Range(0, random.Next(0, 6)).Select(index => Area(11 + index, 10 + index)).ToArray();
                    var config = Map(rows);
                    foreach (var row in rows) {
                        config.Orders[row.Map] = random.Next(-3, 6);
                        if (random.Next(3) == 0) config.ClosedMaps.Add(row.Map);
                        if (random.Next(4) == 0) config.Limits.Add(((int)O.FunctionType.Map, row.Map));
                        if (random.Next(4) == 0) config.Visible[row.Map] = new[] { 0, 1, 1 };
                        if (random.Next(5) == 0) config.Visible.Remove(row.Map);
                        if (random.Next(4) == 0) row.Areas = Array.Empty<int>();
                    }
                    config.AccessSecondFalse = random.Next(5) == 0; config.MapLimitSecond = random.Next(5) == 0;
                    config.Rewards[601] = new[] { new KeyValuePair<int, double>(41400, random.Next(-1, 2)), new KeyValuePair<int, double>(9999, 1) };
                    Compare(config);
                }
                File.WriteAllText(Path.Combine(work, "ordinary-source-rules-result.json"), "{\"success\":true,\"checks\":" + checks + ",\"cases\":" + cases + "}");
                Debug.Log("ORDINARY_SOURCE_RULES_RUNTIME_PASSED: " + checks + " checks / " + cases + " cases");
                EditorApplication.Exit(0);
            } catch (Exception error) {
                if (!string.IsNullOrEmpty(work)) File.WriteAllText(Path.Combine(work, "failure.txt"), error.ToString());
                Debug.LogException(error); EditorApplication.Exit(1);
            }
        }
    }
}
