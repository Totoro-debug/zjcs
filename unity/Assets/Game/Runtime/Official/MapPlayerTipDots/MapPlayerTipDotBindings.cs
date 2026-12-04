using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BagTipDots;
using EquipPos = Zjcs.Official.BagTipDots.EquipPos;
namespace Zjcs.Official.MapPlayerTipDots
{
    // No predicates are implemented by these contracts. The map/UI owner must
    // supply the same original player's live state, parsers and event dispatch.
    public interface IMapPlayerTipDotContext
    {
        IMapTipPlayer MainPlayer { get; }
        IMapTipSettings GameSettings { get; }
        IMapTipProfessionParser ProfessionBaseInfoParser { get; }
        IMapTipEquipParser EquipTypeInfoParser { get; }
        string GetItemNameText(int itemId);
    }
    public interface IMapTipPlayer
    {
        Profession Profession { get; }
        float HpPercent { get; }
        event Action<Profession,Profession> OnProfessionChange;
        event Action<Profession> OnProfessionPromote;
        event Action<int,ItemType,int,ulong,ulong> OnSkillUpdate;
        event Action<int,ItemType,int,int> OnSkillExchange;
        event Action<EquipPos,ulong,ulong> OnEquipUpdate;
        event Action<MapTipItem,long,object> OnItemCountUpdate;
        event Action<float> OnHpUpdate;
        bool TryGetEquip(EquipPos pos, out MapTipItem item);
        bool HasItemByType(List<ItemType> types);
        MapTipItem GetItem(ulong itemIndex);
        MapTipItem GetItemById(int itemId);
        Dictionary<ItemType,List<MapTipItem>> GetEquipSkills(int plan);
        void GetSkillItems(int plan, List<MapTipItem> output);
        IEnumerable<MapTipItem> FindItemsByType(ItemType type);
        Dictionary<int,ulong> GetSkillSlotData(int plan, ItemType type);
        bool IsSkillAvailableForCurProfession(int skillId);
        bool IsSkillEquippedInPlan(int skillId, int plan);
        bool HasCureItem();
    }
    public abstract class MapTipItem { public abstract int Id { get; } public abstract MapTipItemInfo Info { get; } }
    public abstract class MapTipItemInfo { public abstract int ClassId { get; } public abstract ItemType ItemType { get; } public abstract object PartInfo { get; } }
    public interface IMapTipSettings { int SkillPlanMaxCount { get; } float PlayerHpRedDotThreshold { get; } ISet<ItemType> EquipTypes { get; } }
    public interface IMapTipProfessionParser { MapTipProfessionInfo Get(Profession profession); bool IsSkillAvailableForProfession(int skill, Profession profession); }
    public abstract class MapTipProfessionInfo { public abstract int Rank { get; } }
    public interface IMapTipEquipParser
    {
        int CanEquip(Profession profession, ItemType type, EquipPos pos);
        EquipPos GetEquipPosByItemType(ItemType type);
        List<ItemType> GetSupportEquipTypeByProfession(EquipPos pos, Profession profession);
    }
    public abstract class MapTipCookingInfo { public abstract CookingType Type { get; } }
    public struct MapTipSkillInfo { public ItemType SkillKind; public int Slot; }
    public interface IMapTipNodeEventCenter { Action<int> OnSkillPlanChanged { get; set; } }
    internal static class EnumListClone
    {
        // Selected original ListCloner<T>.Fill enum/value branch. In particular,
        // self-fill creates a fresh list; it never clears its own source.
        public static void Fill<T>(ref List<T> target, List<T> source) where T:struct,Enum
        {
            if(source == null) { target = null; return; }
            if(target == null || target == source) target = new List<T>(); else target.Clear();
            target.AddRange(source);
        }
    }
}
