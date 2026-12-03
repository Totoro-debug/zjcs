// Independent storage adapters for complete raw tables, never the reduced
// runtime catalog. Query algorithms are inserted unchanged by the generator.
public enum MapRegionStatus { None=0,Private=1,Public=2 }
public enum FunctionType { Map=13 }
public enum ItemType { RandomReward=110 }
public enum Quality { None=0 }
public enum ElementType { None=0 }
public sealed class ItemMapLocationMapAreaData { public int MapClassId; public List<int> Areas; }
public sealed class ItemMapLocationData { public List<ItemMapLocationMapAreaData> AreaDatas; public List<int> RuleIds; }
public abstract class ICondition
{
    public abstract bool IsMet(DataHub hub);
    public bool IsMet(Player player)=>IsMet(new DataHub(player));
    public sealed class DataHub
    {
        readonly Player player;
        public DataHub(Player player){this.player=player;}
        public bool TryGetPlayer(out Player result){result=player;return player!=null;}
    }
}
public sealed partial class MapWorldActivedCondition : ICondition { public int MapClassId; }
public sealed class OpaqueCondition : ICondition { public override bool IsMet(DataHub hub)=>throw new NotSupportedException("Outside exercised original condition closure."); }
public abstract class MapPartInfoBase { public abstract MapRegionStatus MapDefaultRegionStatus {get;} public ICondition AccessibleCondition; }
public sealed partial class MapWorldInfo : MapPartInfoBase { public int ClassId,Order; public bool IsDefaultPublicMap; }
public sealed class MapInfoManager
{
    public static MapInfoManager Instance;
    public readonly Dictionary<int,MapWorldInfo> Rows=new Dictionary<int,MapWorldInfo>();
    public MapPartInfoBase GetMapPartInfo(int id)=>Rows.TryGetValue(id,out var row)?row:null;
}
public sealed partial class Player
{
    public readonly Dictionary<int,List<int>> WorldMapRegionProgressDict=new Dictionary<int,List<int>>();
    public readonly Dictionary<int,List<MapRegionStatus>> MapRegionStatusDict=new Dictionary<int,List<MapRegionStatus>>();
    public Action<int,int,MapRegionStatus,MapRegionStatus> OnMapStatusUpdate;
    public Func<int,bool> Limited;
    public bool IsFunctionLimit(FunctionType type,int id)=>Limited(id);
}
public sealed class MapRegionInfo { public int ClassId,Region,Order; }
public sealed partial class MapRegionInfoParser
{
    public readonly Dictionary<int,Dictionary<int,int>> MapAreaDict=new Dictionary<int,Dictionary<int,int>>();
    public readonly Dictionary<int,Dictionary<int,MapRegionInfo>> Regions=new Dictionary<int,Dictionary<int,MapRegionInfo>>();
    public MapRegionInfo Get(int map,int region)=>Regions[map][region];
    public Dictionary<int,MapRegionInfo> GetMapRegionDict(int map)=>Regions[map];
}
public sealed class ItemInfo { public int ClassId,Rank; public ItemType ItemType; public ElementType ElementType; public Quality Quality; }
public interface IItemFilter { bool CheckValid(ItemInfo item); }
public sealed class RandomItemRangeSelectorBase { public Dictionary<ItemInfo,int> GetRandomItemRange(ICondition.DataHub hub)=>throw new NotSupportedException(); }
public sealed class RandomRewardInfo
{
    public int Id,Rank;
    public Quality Quality;
    public List<int> IdList,WeightOfIdList;
    public List<IItemFilter> ItemFilters=new List<IItemFilter>();
    public List<ItemType> ItemTypes=new List<ItemType>();
    public List<ElementType> ElementTypes=new List<ElementType>();
    public HashSet<int> BlackList;
    public RandomItemRangeSelectorBase RandomItemRangeSelector;
}
public interface IRandomItemAwardContext { }
public interface IRandomItemWeightAgent
{
    Dictionary<ItemInfo,int> InitTransformWeights(RandomRewardInfo info,Dictionary<ItemInfo,int> weights,Func<ItemInfo,bool> filter,IRandomItemAwardContext context);
}
public sealed class ItemInfoParser
{
    public readonly Dictionary<int,ItemInfo> Rows=new Dictionary<int,ItemInfo>();
    public ItemInfo Get(int id)=>Rows.TryGetValue(id,out var row)?row:null;
}
public class ParserBase { public ConfigManager ConfigManager=>new ConfigManager(); }
public sealed class ConfigManager { public T GetParser<T>() where T:class => Parsers.Instance.ItemInfoParser as T; }
public sealed partial class ItemInfoManager
{
    public static readonly ItemInfoManager Instance=new ItemInfoManager();
    public List<ItemInfo> GetQualityTypedItems(Quality quality,ItemType type)=>Parsers.Instance.ItemInfoParser.Rows.Values.Where(row=>row.Quality==quality&&row.ItemType==type).ToList();
    public List<ItemInfo> GetItemsByType(ItemType type)=>Parsers.Instance.ItemInfoParser.Rows.Values.Where(row=>row.ItemType==type).ToList();
}
public sealed partial class RandomRewardInfoParser : ParserBase
{
    public readonly Dictionary<int,RandomRewardInfo> Rows=new Dictionary<int,RandomRewardInfo>();
    public RandomRewardInfo Get(int id)=>Rows.TryGetValue(id,out var row)?row:null;
}
public sealed class RewardRuleInfo { public int Id,Order;public ICondition Condition; public List<int> IdList,WeightList; }
public sealed partial class RewardRuleInfoParser
{
    public readonly Dictionary<int,List<int>> mOrderedIndex=new Dictionary<int,List<int>>();
    public readonly Dictionary<(int,int),RewardRuleInfo> Rows=new Dictionary<(int,int),RewardRuleInfo>();
    public RewardRuleInfo Get(int id,int order)=>Rows[(id,order)];
}
public static class Diagnostics { public static void ReportError(string method)=>throw new InvalidOperationException("Unexpected original diagnostic: "+method); }
public sealed class Parsers
{
    public static Parsers Instance;
    public readonly MapRegionInfoParser MapRegionInfoParser=new MapRegionInfoParser();
    public readonly ItemInfoParser ItemInfoParser=new ItemInfoParser();
    public readonly RandomRewardInfoParser RandomRewardInfoParser=new RandomRewardInfoParser();
}
public sealed class RawConfiguration
{
    public readonly RewardRuleInfoParser Rewards=new RewardRuleInfoParser();
    public readonly Dictionary<int,ItemMapLocationData> Locations=new Dictionary<int,ItemMapLocationData>();
    public RawConfiguration(JObject tables)
    {
        Parsers.Instance=new Parsers();MapInfoManager.Instance=new MapInfoManager();
        foreach(var row in tables["item"])
            Parsers.Instance.ItemInfoParser.Rows.Add(row.Value<int>("ClassId"),row.ToObject<ItemInfo>());
        foreach(var row in tables["map_world"])
        {
            var info=new MapWorldInfo{ClassId=row.Value<int>("ClassId"),Order=row.Value<int>("Order"),IsDefaultPublicMap=row.Value<bool>("IsDefaultPublicMap")};var condition=row["AccessibleCondition"];
            info.AccessibleCondition=condition.Type==JTokenType.Null ? null : condition.Value<string>("_type")=="MapWorldActivedCondition"
                ? (ICondition)new MapWorldActivedCondition{MapClassId=condition.Value<int>("MapClassId")} : new OpaqueCondition();
            MapInfoManager.Instance.Rows.Add(info.ClassId,info);
        }
        foreach(var row in tables["map_region"])
        {
            var info=row.ToObject<MapRegionInfo>();var parser=Parsers.Instance.MapRegionInfoParser;
            if(!parser.Regions.ContainsKey(info.ClassId)){parser.Regions.Add(info.ClassId,new Dictionary<int,MapRegionInfo>());parser.MapAreaDict.Add(info.ClassId,new Dictionary<int,int>());}
            parser.Regions[info.ClassId].Add(info.Region,info);
            foreach(int area in row["Areas"].Values<int>())parser.MapAreaDict[info.ClassId].Add(area,info.Region);
        }
        foreach(var row in tables["item_map_location"])Locations.Add(row.Value<int>("ItemId"),row["Data"].ToObject<ItemMapLocationData>());
        foreach(var row in tables["random_reward"])
        {
            var info=new RandomRewardInfo{Id=row.Value<int>("Id"),Rank=row.Value<int>("Rank"),Quality=(Quality)row.Value<int>("Quality"),
                IdList=row["IdList"].Type==JTokenType.Null?null:row["IdList"].Values<int>().ToList(),WeightOfIdList=row["WeightOfIdList"].Values<int>().ToList(),
                RandomItemRangeSelector=row["RandomItemRangeSelector"].Type==JTokenType.Null?null:new RandomItemRangeSelectorBase()};
            Parsers.Instance.RandomRewardInfoParser.Rows.Add(info.Id,info);
        }
        foreach(var row in tables["reward_rule"])
        {
            var info=new RewardRuleInfo{Id=row.Value<int>("Id"),Order=row.Value<int>("Order"),Condition=row["Condition"].Type==JTokenType.Null?null:new OpaqueCondition(),
                IdList=row["IdList"].Type==JTokenType.Null?null:row["IdList"].Values<int>().ToList(),WeightList=row["WeightList"].Type==JTokenType.Null?null:row["WeightList"].Values<int>().ToList()};
            Rewards.Rows.Add((info.Id,info.Order),info);
            if(!Rewards.mOrderedIndex.TryGetValue(info.Id,out var list)){list=new List<int>();Rewards.mOrderedIndex.Add(info.Id,list);}
            list.Add(info.Order);
        }
        foreach(var list in Rewards.mOrderedIndex.Values)list.Sort();
    }
    public Player Project(Zjcs.Offline.Progression.OfflineMainlineSave save,Func<int,bool> limited)
    {
        var result=new Player{Limited=limited};
        foreach(var map in save.World.Maps)
        {
            result.WorldMapRegionProgressDict.Add(map.MapClassId,map.Regions.Select(row=>row.Progress).ToList());
            result.SetMapRegionStatus(map.MapClassId,-1,MapRegionStatus.None);
            foreach(var goddess in save.World.ActivatedGoddessRegions.Where(row=>row.MapClassId==map.MapClassId))
                result.SetMapRegionStatus(map.MapClassId,goddess.Region,MapRegionStatus.Public);
        }
        return result;
    }
}
