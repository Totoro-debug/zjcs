// Parser leaves for unchanged original source generators, backed by decoded inputs.
public interface IItemSourceNationShopAgent { bool TryGetOrderedSources(int itemId, out IReadOnlyList<NationShopItemSourceData> sources); }
public enum ConditionType { Always, Other }
public class Condition { public ConditionType Type; }
public class Player {
    public HashSet<int> Accessible = new HashSet<int>();
    public PlayerShops PlayerShop = new PlayerShops();
    public bool IsMapAccessible(int id) => Accessible.Contains(id);
}
public static class Time { public static int frameCount; }
public class PlayerShopGoodsDataWrap { public ShopGoodsInfo Info; public long Inventory; public int ShopId, GoodId; }
public class PlayerShopRecord { public Dictionary<int,long> BuyCounts = new Dictionary<int,long>(); }
public class PlayerShops {
    public Dictionary<int,PlayerShopRecord> ShopRecordManager = new Dictionary<int,PlayerShopRecord>();
    public Dictionary<(int shop,int item),PlayerShopGoodsDataWrap> Runtime = new Dictionary<(int,int),PlayerShopGoodsDataWrap>();
    public bool TryGetItemShopGoodsDataByShopId(int shop,int item,bool inventoryLimit,out PlayerShopGoodsDataWrap result) {
        if(Runtime.TryGetValue((shop,item),out result)&&(!inventoryLimit||result.Inventory>0))return true;
        result=null;return false;
    }
}
public class ItemSourceDataManager {
    public static ItemSourceDataManager Instance = new ItemSourceDataManager();
    public IItemSourceNationShopAgent Agent;
    public bool TryGetAgent(ItemSourceType type,out IItemSourceNationShopAgent agent) { agent=Agent;return agent!=null; }
}
public class ItemSourceBlockData : ItemSourceData { public int BlockCondition; public ItemSourceBlockData(int id, ItemSourceType type, int condition) : base(id, type) { BlockCondition = condition; } }
public class QuickBuyInfo { public int ItemId; }
public class ItemSourceInfo { public int Id, BlockCondition; public ItemSourceType ItemSourceType; public string Param; }
public class ItemMergeInfo { public int ProductId; }
public class ItemInfo { public int ClassId; public ItemType ItemType; }
public class TradingPostItemInfo { public int ClassId; public bool ShowItemSource; }
public class ItemMapLocationInfo { }
public class ShopLevelGroupInfo { public int Id, Level, ShopId; }
public class ShopInfo { public int Id; public List<int> FixedGoodsList; }
public class ShopGoodsInfo { public int Id, ItemId; public long Inventory, TotalBuyCountLimit; }
public class MapWorldInfo { public int ClassId, Order; public bool GmOnly; }
public class WorldStageTagEntityInfo { public int MapClassId, Region, LoEntityId, EntityClassId; }
public class EntityExtraDataComponentInfoIntData { public EntityExtraDataType Key; public int Value; }
public class EntityExtraDataComponentInfo { public List<EntityExtraDataComponentInfoIntData> IntDataList; }
public class EntityExtraDataComponent { public EntityExtraDataComponentInfo Info; }
public class Entity { public EntityExtraDataComponent Extra; public T GetComponent<T>() where T:class => Extra as T; }
public class Rows<T> { public T[] Values; public T[] GetAll() => Values; public T[] Get() => Values; }
public class ShopInfoParser { public Dictionary<int, ShopInfo> Rows; public ShopInfo Get(int id) => Rows.TryGetValue(id, out var row) ? row : null; }
public class ShopGoodsInfoParser { public Dictionary<int, ShopGoodsInfo> Rows; public ShopGoodsInfo Get(int id) => Rows.TryGetValue(id, out var row) ? row : null; }
public class ShopLevelGroupInfoParser {
    public ShopLevelGroupInfo[] Rows;
    public IReadOnlyDictionary<int, ShopLevelGroupInfo> GetLevelInfos(int id) {
        var result = new SortedDictionary<int, ShopLevelGroupInfo>();
        foreach (var row in Rows.Where(row => row.Id == id)) result[row.Level] = row;
        return result.Count == 0 ? null : result;
    }
}
public class ItemInfoParser { public Dictionary<int, ItemInfo> Rows; public ItemInfo Get(int id) => Rows.TryGetValue(id, out var row) ? row : null; }
public class MapWorldInfoParser { public Dictionary<int, MapWorldInfo> Rows; public MapWorldInfo Get(int id) => Rows.TryGetValue(id, out var row) ? row : null; }
public class ItemMapLocationInfoParser { public Dictionary<int, ItemMapLocationInfo> Rows; public Dictionary<int, ItemMapLocationInfo> GetAllLocationInfos() => Rows; }
public class ConditionInfoParser { public int GetCondition(int id) => id; }
public class EcDataCenterParser { public Dictionary<int, Entity> Rows; public Entity GetCommonPrefab(int id) => Rows[id]; }
public class WorldStageTagMapInfoParser { public List<WorldStageTagEntityInfo> Rows; public List<WorldStageTagEntityInfo> GetWorldStageTagEntityInfos(string key) => key == "国度商人" ? Rows : null; }
public class Settings { public List<ItemType> NationShopItemSourceAttentionItemType; public int NationShopItemSourceMaxShowCount; }
public class MapInfoManager { public static MapInfoManager Instance = new MapInfoManager(); public MapWorldInfo GetMapPartInfo(int id) => Parsers.Instance.MapWorldInfoParser.Get(id); }
public class Parsers {
    public static Parsers Instance;
    public static Settings GameSettings;
    public Rows<QuickBuyInfo> QuickBuyInfoParser;
    public Rows<ItemSourceInfo> ItemSourceInfoParser;
    public Rows<ItemMergeInfo> ItemMergeInfoParser;
    public Rows<CookingInfo> CookingInfoParser;
    public Rows<TradingPostItemInfo> TradingPostItemInfoParser;
    public ShopInfoParser ShopInfoParser;
    public ShopGoodsInfoParser ShopGoodsInfoParser;
    public ShopLevelGroupInfoParser ShopLevelGroupInfoParser;
    public ItemInfoParser ItemInfoParser;
    public MapWorldInfoParser MapWorldInfoParser;
    public ItemMapLocationInfoParser ItemMapLocationInfoParser;
    public WorldStageTagMapInfoParser WorldStageTagMapInfoParser;
    public EcDataCenterParser EcDataCenterParser;
    public ConditionInfoParser ConditionInfoParser = new ConditionInfoParser();
    static Rows<T> Read<T>(JToken table) => new Rows<T> { Values = table.ToObject<T[]>() };
    public Parsers(JObject data) {
        var t = data["Tables"];
        QuickBuyInfoParser = Read<QuickBuyInfo>(t["quick_buy"]); ItemSourceInfoParser = Read<ItemSourceInfo>(t["item_source"]);
        ItemMergeInfoParser = Read<ItemMergeInfo>(t["item_merge"]); TradingPostItemInfoParser = Read<TradingPostItemInfo>(t["trading_post_item"]);
        CookingInfoParser = new Rows<CookingInfo> { Values = t["cooking"].Select(row => new CookingInfo { Id = (int)row["Id"], Condition = new Condition { Type = (string)row["Condition"]["_type"] == "AlwaysCondition" ? ConditionType.Always : ConditionType.Other } }).ToArray() };
        ItemInfoParser = new ItemInfoParser { Rows = t["item"].ToObject<ItemInfo[]>().ToDictionary(row => row.ClassId) };
        ShopInfoParser = new ShopInfoParser { Rows = t["shop"].ToObject<ShopInfo[]>().ToDictionary(row => row.Id) };
        ShopGoodsInfoParser = new ShopGoodsInfoParser { Rows = t["shop_goods"].ToObject<ShopGoodsInfo[]>().ToDictionary(row => row.Id) };
        ShopLevelGroupInfoParser = new ShopLevelGroupInfoParser { Rows = t["shop_level_group"].ToObject<ShopLevelGroupInfo[]>() };
        MapWorldInfoParser = new MapWorldInfoParser { Rows = data["WorldMaps"].ToObject<MapWorldInfo[]>().ToDictionary(row => row.ClassId) };
        ItemMapLocationInfoParser = new ItemMapLocationInfoParser { Rows = t["item_map_location"].ToDictionary(row => (int)row["ItemId"], _ => new ItemMapLocationInfo()) };
        WorldStageTagMapInfoParser = new WorldStageTagMapInfoParser { Rows = data["TagEntities"].Select(row => new WorldStageTagEntityInfo { MapClassId = (int)row[0], Region = (int)row[1], LoEntityId = (int)row[2], EntityClassId = (int)row[3] }).ToList() };
        var groups = data["Membership"].GroupBy(row => (int)row["EntityClassId"]).ToDictionary(group => group.Key, group => group.Select(row => (int)row["ShopLevelGroupId"]).Distinct().Single());
        EcDataCenterParser = new EcDataCenterParser { Rows = WorldStageTagMapInfoParser.Rows.Select(row => row.EntityClassId).Distinct().ToDictionary(id => id,
            id => new Entity { Extra = new EntityExtraDataComponent { Info = new EntityExtraDataComponentInfo { IntDataList = new List<EntityExtraDataComponentInfoIntData> { new EntityExtraDataComponentInfoIntData { Key = EntityExtraDataType.ShopLevelGroupId, Value = groups.TryGetValue(id, out var value) ? value : -1 } } } } }) };
        GameSettings = new Settings { NationShopItemSourceMaxShowCount=(int)t["game_settings"]["NationShopItemSourceMaxShowCount"], NationShopItemSourceAttentionItemType = t["game_settings"]["NationShopItemSourceAttentionItemType"].ToObject<List<ItemType>>() };
        Instance = this;
    }
}
