// Test storage boundary: only the source generators and the null-context selector run here.
public interface IItemSourceAgent { IEnumerable<ItemSourceData> GenerateSourceData(); IEnumerable<ItemSourceType> GetSourceTypes(); }
public class ItemSourceData {
    public int ItemId; public ItemSourceType SourceType;
    public ItemSourceData(int id,ItemSourceType type){ItemId=id;SourceType=type;}
}
public class ItemSourceBlockData:ItemSourceData {
    public ICondition Condition;
    public ItemSourceBlockData(int id,ItemSourceType type,ICondition condition):base(id,type){Condition=condition;}
}
public class Player {}
public interface IItemFilter {}
public class ICondition {
    public class DataHub {}
    public bool IsMet(DataHub value)=>throw new InvalidOperationException("The original source preview must keep its null player context.");
}
public enum SubRank { None }
public class ItemInfo { public int ClassId;public ItemType ItemType;public Quality Quality;public ElementType ElementType; }
public class TreasureInfo { public int ClassId,TreasurePieceId; }
public class ItemSourceInfo { public int Id,BlockCondition;public ItemSourceType ItemSourceType;public string Param; }
public class ChestInfo { public int ClassId;public List<int> RewardRules; }
public class GachaInfo { public int ChestId;public AchievementType CountAchievementType; }
public class TreasureGachaInfo { public int ChestGachaId,MapClassId;public List<int> ChestGachaItems;public ICondition Condition; }
public class ArenaSeasonLimitedTreasureInfo { public int Season;public Dictionary<ArenaSeasonAwardSlot,int> SlotItemIds; }
public class Table<T> {
    public T[] Rows;readonly Func<T,int> key;
    public Table(T[] rows,Func<T,int> key=null){Rows=rows;this.key=key;}
    public T[] GetAll()=>Rows;
    public T[] Get()=>Rows;
    public T Get(int id)=>Rows.FirstOrDefault(row=>key(row)==id);
}
public class ItemInfoParser:Table<ItemInfo> {
    public ItemInfoParser(ItemInfo[] rows):base(rows,row=>row.ClassId){}
}
public class TreasureGachaInfoParser:Table<TreasureGachaInfo> {
    public TreasureGachaInfoParser(TreasureGachaInfo[] rows):base(rows,row=>row.ChestGachaId){}
    public List<int> GetGachaIdsByTreasureId(int id){
        var values=Rows.Where(row=>row.ChestGachaItems.Contains(id)).Select(row=>row.ChestGachaId).ToList();
        if(values.Count>0)return values;
        int treasure=Formula.GetTreasureIdByPieceId(id);
        values=Rows.Where(row=>row.ChestGachaItems.Contains(treasure)).Select(row=>row.ChestGachaId).ToList();return values.Count>0?values:null;
    }
    public bool TryGetTreasureGachaInfos(int map,out Dictionary<int,TreasureGachaInfo> values){values=Rows.Where(row=>row.MapClassId==map).ToDictionary(row=>row.ChestGachaId);return values.Count>0;}
}
public class MapRegionInfo { public int ClassId,Region;public List<int> DropItems; }
public class MapRegionInfoParser {
    readonly Dictionary<int,MapRegionInfo> drops=new Dictionary<int,MapRegionInfo>();
    public MapRegionInfoParser(MapRegionInfo[] rows){foreach(var group in rows.GroupBy(row=>row.ClassId))foreach(var row in group)foreach(int id in row.DropItems)drops[id]=row;}
    public MapRegionInfo GetInfoByDropItemId(int id){drops.TryGetValue(id,out var row);return row;}
}
public static class Formula {
    public static int GetTreasureIdByPieceId(int piece)=>Parsers.Instance.TreasureInfoParser.Rows.FirstOrDefault(row=>row.TreasurePieceId==piece)?.ClassId??0;
    public static int GetPieceIdByTreasureId(int treasure)=>Parsers.Instance.TreasureInfoParser.Rows.First(row=>row.ClassId==treasure).TreasurePieceId;
}
public static class CollectionExtensions {
    public static TValue GetValueOrDefault<TKey,TValue>(IReadOnlyDictionary<TKey,TValue> values,TKey key){values.TryGetValue(key,out var value);return value;}
}
public class ConditionInfoParser { public ICondition GetCondition(int id)=>throw new InvalidOperationException("Bind a newly configured source condition."); }
public class RewardRuleInfoParser {
    readonly JObject tables;
    public RewardRuleInfoParser(JObject tables){this.tables=tables;}
    public IEnumerable<(int itemId,double probability,int count)> GetRewardItemsProbabilitiesAndQuantitiesExpandRandomReward(
        int id,ICondition.DataHub player,int level,SubRank rank,List<IItemFilter> filters,bool minimum)
    {
        if(player!=null||filters!=null||level!=-1||rank!=SubRank.None||minimum)throw new InvalidOperationException("Unexpected original source context.");
        var rule=tables["reward_rule"].Single(row=>row.Value<int>("Id")==id);
        if(rule["Condition"].Type!=JTokenType.Null || rule["LevelCountId"].Type!=JTokenType.Null || rule["SubRankCountId"].Type!=JTokenType.Null)
            throw new InvalidOperationException("Review a newly conditional element reward.");
        int[] ids=rule["IdList"].Values<int>().ToArray();int[] weights=rule["WeightList"].Values<int>().ToArray();
        for(int i=0;i<ids.Length;i++){
            if(weights[i]<=0)continue;
            var package=tables["random_reward"].Single(row=>row.Value<int>("Id")==ids[i]);
            var selector=package["RandomItemRangeSelector"].ToObject<RandomItemRangeTreasureGachaSelector>();
            foreach(var item in selector.GetRandomItemRange(null))if(item.Value>0)yield return(item.Key.ClassId,1,1);
        }
    }
}
public class Parsers {
    public static Parsers Instance;
    public ItemInfoParser ItemInfoParser;
    public Table<TreasureInfo> TreasureInfoParser;
    public Table<ItemSourceInfo> ItemSourceInfoParser;
    public Table<ChestInfo> ChestInfoParser;
    public Table<GachaInfo> GachaInfoParser;
    public Table<ArenaSeasonLimitedTreasureInfo> ArenaSeasonLimitedTreasureInfoParser;
    public TreasureGachaInfoParser TreasureGachaInfoParser;
    public MapRegionInfoParser MapRegionInfoParser;
    public RewardRuleInfoParser RewardRuleInfoParser;
    public ConditionInfoParser ConditionInfoParser=new ConditionInfoParser();
    public static void Load(JObject tables){
        var wanted=new HashSet<int>(tables["treasure"].SelectMany(row=>new[]{row.Value<int>("ClassId"),row.Value<int>("TreasurePieceId")}));
        Instance=new Parsers {
            ItemInfoParser=new ItemInfoParser(tables["item"].ToObject<ItemInfo[]>()),
            TreasureInfoParser=new Table<TreasureInfo>(tables["treasure"].ToObject<TreasureInfo[]>()),
            ItemSourceInfoParser=new Table<ItemSourceInfo>(tables["item_source"].ToObject<ItemSourceInfo[]>().Where(row=>wanted.Contains(row.Id)).ToArray()),
            ChestInfoParser=new Table<ChestInfo>(tables["chest"].ToObject<ChestInfo[]>(),row=>row.ClassId),
            GachaInfoParser=new Table<GachaInfo>(tables["gacha"].ToObject<GachaInfo[]>()),
            ArenaSeasonLimitedTreasureInfoParser=new Table<ArenaSeasonLimitedTreasureInfo>(tables["arena_season_limited_treasure"].ToObject<ArenaSeasonLimitedTreasureInfo[]>()),
            TreasureGachaInfoParser=new TreasureGachaInfoParser(tables["treasure_gacha"].ToObject<TreasureGachaInfo[]>()),
            MapRegionInfoParser=new MapRegionInfoParser(tables["map_region"].ToObject<MapRegionInfo[]>()),RewardRuleInfoParser=new RewardRuleInfoParser(tables)
        };
    }
}
