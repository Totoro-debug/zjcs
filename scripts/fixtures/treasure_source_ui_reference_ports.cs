public struct ItemSourceDataWrap {
    public ItemSourceData SourceData;public long RequireCount;public string CustomTextKey;
    public int ItemId=>SourceData.ItemId;public ItemSourceType SourceType=>SourceData.SourceType;
}
public interface IClientItemSourceHandler {
    LanguageUtils.TextKeyArgWrap GetDesc(ItemSourceDataWrap source);
    bool IsSourceLimited(ItemSourceData data,Player player,out ItemSourceUnLockDescInfo reason);
}
public interface IItemSourceNavigable {
    bool TryGetNavigateData(ItemSourceDataWrap source,IWindowOperator owner,out NavigateData navigation);
}
public static class LanguageUtils {
    public struct TextKeyArgWrap {
        public static TextKeyArgWrap sEmpty=>new TextKeyArgWrap(string.Empty);
        public string Key;public object[] Args;
        public TextKeyArgWrap(string key,params object[] args){Key=key;Args=args;}
    }
    public static string GetEnumKey(ItemSourceType type)=>"ItemSourceType."+type;
    public static string GetRegionNameKey(int map,int region)=>"region_"+map+"_"+region;
    public static string AstrologicalSeasonNameKey(int season)=>"astrological_season_"+season+"_name";
}
public static class MeManager {public static Player MainPlayer;}
public enum ItemType { Other,TreasurePiece }
public enum ElementType { None=0 }
public sealed class ItemInfo {public ItemType ItemType;}
public sealed class ItemInfoParser {public Func<int,ItemInfo> Read;public ItemInfo Get(int id)=>Read(id);}
public static class Formula {public static Func<int,int> ReadPiece;public static int GetTreasureIdByPieceId(int id)=>ReadPiece(id);}
public sealed class TreasureGachaInfo {
    public int ChestGachaId;public List<int> ChestGachaItems;public O.ICondition Condition;
}
public sealed class TreasureGachaInfoParser {
    public Func<IEnumerable<TreasureGachaInfo>> Read;
    public IEnumerable<TreasureGachaInfo> ForeachSortedInfos()=>Read();
}
public sealed class NavigateInfoParser {public Func<string,bool> Has;public object Get(string key)=>Has(key)?new object():null;}
public sealed class Parsers {
    public static Parsers Instance;
    public ItemInfoParser ItemInfoParser;public TreasureGachaInfoParser TreasureGachaInfoParser;
    public O.MapRegionInfoParser MapRegionInfoParser;public O.ArenaSeasonLimitedTreasureInfoParser ArenaSeasonLimitedTreasureInfoParser;
    public NavigateInfoParser NavigateInfoParser;
}
public class ItemSourceChestGachaAgent {
    public Func<ItemSourceData,Tuple<bool,int>> Read;
    public bool TryGetElementType(ItemSourceData data,out ElementType type){var value=Read(data);type=(ElementType)value.Item2;return value.Item1;}
}
public class ItemSourceConfigAgent {
    public Func<ItemSourceData,Tuple<bool,string>> Read;
    public bool TryGetSourceParam(ItemSourceData data,out string param){var value=Read(data);param=value.Item2;return value.Item1;}
}
public sealed class ItemSourceDataManager {
    public static ItemSourceDataManager Instance;
    public ItemSourceChestGachaAgent Chest;public ItemSourceConfigAgent Config;
    public bool TryGetAgent<T>(ItemSourceType type,out T value) where T:class {
        value=(type==ItemSourceType.PreciousChestGacha||type==ItemSourceType.ElementChestGacha?Chest as T:Config as T);return value!=null;
    }
}
public interface IItemSourceHandler { }
public static class JsonUtils {public static T FromJson<T>(string json)=>Newtonsoft.Json.JsonConvert.DeserializeObject<T>(json);}
public struct NavigateData {
    public ENavigateType Type;public NavigateParamBase Param;
    public NavigateData(ENavigateType type,NavigateParamBase param){Type=type;Param=param;}
}
public abstract class NavigateParamBase { }
public sealed class ChestGachaPanelNavigateParam:NavigateParamBase {
    public ElementType ElementType;public int ChestGachaId,SourceItemId;public IWindowOperator WindowOperator;
}
public sealed class NavigateKeyNavigateParam:NavigateParamBase {public string NavigateKey;}
public sealed class MapRegionNavigateParam:NavigateParamBase {public int MapClassId,MapRegion;}
public static class Diagnostics {public static Action<string> OnError;public static void ReportError(string method)=>OnError(method);}
