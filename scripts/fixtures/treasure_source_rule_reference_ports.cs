public struct ItemSourceUnLockDescInfo { public ItemSourceLimitCode LimitCode;public string UnLockDesc;public object[] Args; }
public interface IItemSourceHandler {
    ItemSourceType SourceType { get; }
    bool IsSourceLimited(ItemSourceData source,Player player,out ItemSourceUnLockDescInfo reason);
    bool CanGet(ItemSourceData source,Player player,int safeNum);
}
public sealed class ICondition {
    public Func<Player,bool> Evaluate;
    public bool IsMet(Player player)=>Evaluate(player);
}
public class Player {
    public Func<int,long,bool> ReadItem;
    public Func<int,int,bool> ReadRegion;
    public Func<bool> ReadArenaLimit;
    public int ArenaAwardSeasonId;
    public bool HasItem(int id,long count)=>ReadItem(id,count);
    public bool RegionIsActived(int map,int region)=>ReadRegion(map,region);
    public bool IsFunctionLimit(FunctionType type)=>ReadArenaLimit();
}
public class FurnitureInfo { public int ClassId; }
public class MapRegionInfo { public int ClassId,Region; }
public class TreasureInfo { public int ClassId,TreasurePieceId; }
public class ArenaSeasonLimitedTreasureInfo { public int SeasonInterval;public Dictionary<ArenaSeasonAwardSlot,int> SlotItemIds; }
public class TreasureInfoParser {
    readonly TreasureInfo[] rows;public TreasureInfoParser(TreasureInfo[] rows){this.rows=rows;}public TreasureInfo[] GetAll()=>rows;
}
public class FurnitureInfoParser { public Func<int,FurnitureInfo> Read;public FurnitureInfo Get(int id)=>Read(id); }
public class MapRegionInfoParser { public Func<int,MapRegionInfo> Read;public MapRegionInfo GetInfoByDropItemId(int id)=>Read(id); }
public class GachaInfo { public ICondition Condition; }
public class TreasureGachaInfoParser {
    public Func<int,List<int>> ReadIds;public Func<int,GachaInfo> Read;
    public List<int> GetGachaIdsByTreasureId(int id)=>ReadIds(id);
    public GachaInfo Get(int id)=>Read(id);
}
public class Settings { public int ChestGachaItemId; }
public class Parsers {
    public static Parsers Instance;
    public static Settings GameSettings=new Settings();
    public FurnitureInfoParser FurnitureInfoParser;
    public MapRegionInfoParser MapRegionInfoParser;
    public TreasureGachaInfoParser TreasureGachaInfoParser;
    public ArenaSeasonLimitedTreasureInfoParser ArenaSeasonLimitedTreasureInfoParser;
}
public class ParserBase { public ConfigManager ConfigManager; }
public class ConfigManager {
    public TreasureInfoParser Treasures;
    public T GetParser<T>() where T:class => Treasures as T;
}
public static class CollectionExtensions {
    public static TValue GetValueOrDefault<TKey,TValue>(IReadOnlyDictionary<TKey,TValue> values,TKey key){values.TryGetValue(key,out var result);return result;}
}
public static class Diagnostics {
    public static readonly List<string> Errors=new List<string>();
    public static void ReportError(string method)=>Errors.Add(method);
}
