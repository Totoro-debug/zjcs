public struct ItemSourceUnLockDescInfo { public ItemSourceLimitCode LimitCode; public string UnLockDesc; public object[] Args; }
public interface IItemSourceHandler {
    ItemSourceType SourceType { get; }
    bool IsSourceLimited(ItemSourceData data, Player player, out ItemSourceUnLockDescInfo reason);
    bool CanGet(ItemSourceData data, Player player, int safeNum);
}
public sealed class ICondition {
    readonly Backend backend;
    public ICondition(Backend backend) { this.backend = backend; }
    public bool IsMet(Player player) => backend.ConditionMet();
    public string GetUnLockDesc(Player player) => backend.Description();
    public sealed class DataHub {
        public readonly Player Player;
        public readonly Dictionary<ConditionDataType, long> Values = new Dictionary<ConditionDataType, long>();
        public DataHub(Player player) { Player = player; }
        public void Supply(ConditionDataType type, long value) => Values[type] = value;
    }
}
public sealed class Player {
    readonly Backend backend;
    public Player(Backend backend) { this.backend = backend; }
    public int Level => backend.Level();
    public int SubRank => backend.SubRank();
    public bool HasItem(int id, long count) => backend.HasItem(id, count);
    public bool IsFunctionLimit(FunctionType type, int key = 0) => backend.Function((int)type, key);
    public bool IsMapAccessible(int id) => backend.Access(id);
    public bool TryGetMapRegionVisibilityList(int id, out List<MapRegionStatus> list) {
        bool result = backend.Visibility(id, out var raw);
        list = raw?.Select(value => (MapRegionStatus)value).ToList(); return result;
    }
}
public sealed class QuickBuyInfo { public ICondition Condition; }
public sealed class FunctionLimitInfo { public ICondition Condition; }
public sealed class FurnitureInfo { public int ClassId; }
public sealed class MapRegionInfo { public int Region; }
public sealed class ItemMapLocationMapAreaData { public int MapClassId; public List<int> Areas; }
public sealed class ItemMapLocationData { public List<ItemMapLocationMapAreaData> AreaDatas; public List<int> RuleIds; }
public sealed class QuickBuyInfoParser {
    readonly Backend backend; public QuickBuyInfoParser(Backend backend) { this.backend = backend; }
    public QuickBuyInfo Get(int id) => backend.QuickBuy(id) ? new QuickBuyInfo {
        Condition = backend.Config.QuickCondition ? new ICondition(backend) : null } : null;
}
public sealed class FunctionLimitInfoParser {
    readonly Backend backend; public FunctionLimitInfoParser(Backend backend) { this.backend = backend; }
    public FunctionLimitInfo Get(FunctionType type, int key = 0) => backend.FunctionInfo((int)type, key)
        ? new FunctionLimitInfo { Condition = backend.Config.FunctionCondition ? new ICondition(backend) : null } : null;
}
public sealed class FurnitureInfoParser {
    readonly Backend backend; public FurnitureInfoParser(Backend backend) { this.backend = backend; }
    public FurnitureInfo Get(int id) => backend.Furniture(id) ? new FurnitureInfo { ClassId = id } : null;
}
public sealed class MopUpDungeonInfoParser {
    readonly Backend backend; public MopUpDungeonInfoParser(Backend backend) { this.backend = backend; }
    public int GetUnlockDungeonHighestLevel(Player player, MaterialDungeonType type, out int stage)
        => backend.Dungeon((int)type, out stage);
}
public sealed class ItemMergeInfoParser {
    readonly Backend backend; public ItemMergeInfoParser(Backend backend) { this.backend = backend; }
    public Dictionary<int, long> GetMaterials(int id, long count) => backend.Materials(id, count);
}
public sealed class ItemSourceConfigAgent {
    public Backend Backend; public object Canonical;
    public bool TryGetSourceParam(ItemSourceData data, out string param)
        => Backend.Parameter(data.ItemId, (int)data.SourceType, ReferenceEquals(Canonical, data), out param);
}
public sealed class ItemSourceDataManager {
    public static ItemSourceDataManager Instance;
    public Backend Backend; public object Canonical;
    public bool TryGetAgent(ItemSourceType type, out ItemSourceConfigAgent agent) {
        bool exists = Backend.Agent((int)type);
        agent = exists ? new ItemSourceConfigAgent { Backend = Backend, Canonical = Canonical } : null;
        return exists;
    }
    public bool CanGet(int id, Player player, int safeNum) => Backend.CanGet(id, safeNum);
}
public sealed class ItemMapLocationInfoParser {
    readonly Backend backend; public ItemMapLocationInfoParser(Backend backend) { this.backend = backend; }
    public ItemMapLocationData GetLocationInfos(int id) {
        var data = backend.Locations(id);
        return data == null ? null : new ItemMapLocationData {
            AreaDatas = data.Areas?.Select(row => new ItemMapLocationMapAreaData {
                MapClassId = row.Map, Areas = row.Areas?.ToList() }).ToList(), RuleIds = data.Rules?.ToList() };
    }
}
public sealed class MapRegionInfoParser {
    readonly Backend backend; public MapRegionInfoParser(Backend backend) { this.backend = backend; }
    public MapRegionInfo GetByArea(int map, int area) => new MapRegionInfo { Region = backend.Region(map, area) };
}
public sealed class RewardRuleInfoParser {
    readonly Backend backend; public RewardRuleInfoParser(Backend backend) { this.backend = backend; }
    public IEnumerable<KeyValuePair<int, double>> GetRewardItemsAndProbabilities(int rule, ICondition.DataHub data)
        => backend.Rewards(rule, data.Values.ToDictionary(pair => (int)pair.Key, pair => pair.Value));
}
public static class MapUtils {
    public static Backend Backend;
    public static int MapCompareToAndReturnOrder(int current, int order, int target, out int targetOrder)
        => Backend.Compare(current, order, target, out targetOrder);
}
public sealed class Settings { public int BagualuItemId; }
public sealed class Parsers {
    public static Parsers Instance;
    public static Settings GameSettings;
    public QuickBuyInfoParser QuickBuyInfoParser;
    public FunctionLimitInfoParser FunctionLimitInfoParser;
    public FurnitureInfoParser FurnitureInfoParser;
    public MopUpDungeonInfoParser MopUpDungeonInfoParser;
    public ItemMergeInfoParser ItemMergeInfoParser;
    public ItemMapLocationInfoParser ItemMapLocationInfoParser;
    public MapRegionInfoParser MapRegionInfoParser;
    public RewardRuleInfoParser RewardRuleInfoParser;
    public Parsers(Backend backend) {
        QuickBuyInfoParser = new QuickBuyInfoParser(backend); FunctionLimitInfoParser = new FunctionLimitInfoParser(backend);
        FurnitureInfoParser = new FurnitureInfoParser(backend); MopUpDungeonInfoParser = new MopUpDungeonInfoParser(backend);
        ItemMergeInfoParser = new ItemMergeInfoParser(backend); ItemMapLocationInfoParser = new ItemMapLocationInfoParser(backend);
        MapRegionInfoParser = new MapRegionInfoParser(backend); RewardRuleInfoParser = new RewardRuleInfoParser(backend);
    }
}
public static class Diagnostics { public static Backend Backend; public static void ReportError(string method) => Backend.Error(method); }
