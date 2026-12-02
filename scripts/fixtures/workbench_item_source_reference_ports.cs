// Storage boundaries only. The original source generators and factory run unchanged.
public class Player {}
public sealed class ICondition {
    public int Id;
    public bool IsMet(Player player)=>throw new InvalidOperationException("The data projection cannot evaluate gameplay conditions.");
}
public sealed class ItemInfo {
    public int ClassId;
    public ItemType ItemType;
    public bool CanUse;
    public ItemUseEffectType ItemUseEffectType;
    /*ORIGINAL_ITEM_FACTORY_PROPERTIES*/
}
public sealed class PlayerItemDataWrap { public ItemInfo Info; }
public sealed class GameSettings {
    public List<ItemType> EquipTypes, MonsterSkillTypes, SkillPieceTypes, AppearanceTypes, HomeDecorationTypes, AppearanceChestTypes;
    public Dictionary<ItemType,int> SkillTypes;
}
public sealed class ItemSourceInfo { public int Id, BlockCondition;public ItemSourceType ItemSourceType;public string Param; }
public sealed class QuickBuyInfo { public int ItemId; }
public sealed class ItemMergeInfo { public int ProductId; }
public sealed class ItemMapLocationInfo { public int ItemId; }
public sealed class Table<T> {
    readonly T[] rows;
    public Table(T[] rows){this.rows=rows;}
    public T[] Get()=>rows;
    public T[] GetAll()=>rows;
}
public sealed class ConditionInfoParser {
    readonly Dictionary<int,ICondition> conditions;
    public ConditionInfoParser(JToken rows){conditions=rows.ToDictionary(row=>(int)row["ClassId"],row=>new ICondition{Id=(int)row["ClassId"]});}
    public ICondition GetCondition(int id)=>conditions[id];
}
public sealed class ItemMapLocationInfoParser {
    readonly Dictionary<int,ItemMapLocationInfo> rows;
    public ItemMapLocationInfoParser(ItemMapLocationInfo[] rows){this.rows=rows.ToDictionary(row=>row.ItemId);}
    public Dictionary<int,ItemMapLocationInfo> GetAllLocationInfos()=>rows;
}
public sealed class Parsers {
    public static Parsers Instance;
    public static GameSettings GameSettings;
    public Table<ItemSourceInfo> ItemSourceInfoParser;
    public Table<QuickBuyInfo> QuickBuyInfoParser;
    public Table<ItemMergeInfo> ItemMergeInfoParser;
    public ItemMapLocationInfoParser ItemMapLocationInfoParser;
    public ConditionInfoParser ConditionInfoParser;
    public static void Load(JObject tables){
        GameSettings=tables["game_settings"].ToObject<GameSettings>();
        Instance=new Parsers{
            ItemSourceInfoParser=new Table<ItemSourceInfo>(tables["item_source"].ToObject<ItemSourceInfo[]>()),
            QuickBuyInfoParser=new Table<QuickBuyInfo>(tables["quick_buy"].ToObject<QuickBuyInfo[]>()),
            ItemMergeInfoParser=new Table<ItemMergeInfo>(tables["item_merge"].ToObject<ItemMergeInfo[]>()),
            ItemMapLocationInfoParser=new ItemMapLocationInfoParser(tables["item_map_location"].ToObject<ItemMapLocationInfo[]>()),
            ConditionInfoParser=new ConditionInfoParser(tables["conditions"])
        };
    }
}
