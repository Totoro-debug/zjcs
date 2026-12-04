using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Zjcs.Official.MapPlayerTipDots;
using EquipPos = Zjcs.Official.BagTipDots.EquipPos;

// Predicate stimuli are isolated values. These checks do not substitute a
// player or activate a partial graph in the owning map runtime.
public static class MapPlayerTipNodeValidation
{
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    public static void Verify()
    {
        var context = new Context(); var player = context.Player;
        var hp = new TipDotPlayerHpHasTipConditionNode { Context = context };
        player.Hp = .5f; player.Cure = true; Require(!hp.CheckShowTip(), "Original HP threshold is inclusive");
        player.Hp = .499f; player.Cure = false; Require(!hp.CheckShowTip(), "Low HP without recovery items has no hint");
        player.Cure = true; Require(hp.CheckShowTip(), "Low HP with recovery item has the original hint");
        var mismatch = new TipDotEquipMismatchConditionNode { Context = context, AllEquip = true, EquipPosList = new List<EquipPos>() };
        context.Rank = 2; player.Equipment[EquipPos.Weapon] = new Item(100, ItemType.Sword);
        Require(!mismatch.CheckShowTip() && mismatch.EquipPosList.SequenceEqual(new[] { EquipPos.Weapon, EquipPos.SecondWeapon }),
            "Original all-equipment check selects both weapons at the second profession rank");
        context.CanEquip = false; Require(mismatch.CheckShowTip(), "Original nonzero equip-parser result reports mismatch"); context.CanEquip = true;
        var clone = (TipDotEquipMismatchConditionNode)mismatch.Clone();
        Require(clone.AllEquip && clone.EquipPosList.SequenceEqual(mismatch.EquipPosList) && !ReferenceEquals(clone.EquipPosList,mismatch.EquipPosList),
            "Original enum list clone retains values without aliasing");
        var beforeSelfFill = mismatch.EquipPosList; mismatch.Fill(mismatch);
        Require(!ReferenceEquals(beforeSelfFill,mismatch.EquipPosList) && mismatch.EquipPosList.Count == 2, "Original self-fill creates a new enum list");
        clone.EquipPosList = null; mismatch.Fill(clone); Require(mismatch.EquipPosList == null, "Original null list fill is retained");
        var missing = new TipDotEquipMissConditionNode { Context = context, EquipPosList = new List<EquipPos> { EquipPos.Weapon } };
        player.HasEquipmentItems = true; Require(!missing.CheckShowTip(), "Occupied weapon slot has no missing-equipment hint");
        player.Equipment.Clear(); Require(missing.CheckShowTip(), "Empty equipment slot with a supported item has a hint");
        player.HasEquipmentItems = false; Require(!missing.CheckShowTip(), "Empty slot without a supported item has no hint");
        var skill = new TipDotHasSkillMismatchConditionNode { Context = context, SkillId = 100, AllEquippedSkills = true, ConsiderPlan = true, Plan = 0 };
        typeof(TipDotHasSkillMismatchConditionNode).GetField("mPlayer",BindingFlags.NonPublic|BindingFlags.Instance).SetValue(skill,player);
        player.Skills[0] = new List<MapTipItem> { new Item(100,ItemType.ActiveSkill) };
        context.SkillAvailable = true; Require(!skill.CheckShowTip(), "Profession-compatible equipped skill has no mismatch hint");
        context.SkillAvailable = false; Require(skill.CheckShowTip(), "Incompatible equipped skill uses original profession parser");
        skill.Plan = 1; Require(!skill.CheckShowTip(), "Original plan filter excludes other plans");
        skill.AllEquippedSkills = false; skill.SkillId = 0; Require(!skill.CheckShowTip(), "Invalid skill identity is ignored");
        skill.SkillId = 100; Require(skill.CheckShowTip(), "Individual incompatible skill hint");
        context.SkillAvailable = true;
        var equip = new TipDotSkillCanEquipConditionNode { Context = context, PlanIndex = 0, SkillTypes = new List<ItemType> { ItemType.ActiveSkill } };
        player.Items.Add(new Item(101,ItemType.ActiveSkill)); player.Slots.Clear();
        for(int i=0;i<3;i++)player.Slots.Add(i,0);
        Require(equip.CheckShowTip(), "Available unequipped skill below the original four-slot limit has a hint");
        player.Slots.Add(3,0); Require(!equip.CheckShowTip(), "All four original slots, including zero values, count toward the source limit");
        player.Slots.Clear(); player.Equipped = true; Require(!equip.CheckShowTip(), "Already equipped skill has no equip hint");
        Require(new SkillItemNodeInstanceInfo(100).Equals(new SkillItemNodeInstanceInfo(100)) &&
            !new SkillItemNodeInstanceInfo(100).Equals(new SkillItemNodeInstanceInfo(101)), "Original skill-node instance identity");
    }
    sealed class Item : MapTipItem
    {
        readonly Info info; public Item(int id,ItemType type) { Id=id;info=new Info(id,type); }
        public override int Id {get;} public override MapTipItemInfo Info=>info;
    }
    sealed class Info : MapTipItemInfo
    {
        public Info(int id,ItemType type) {ClassId=id;ItemType=type;}
        public override int ClassId {get;} public override ItemType ItemType {get;} public override object PartInfo=>null;
    }
    sealed class Context : IMapPlayerTipDotContext,IMapTipSettings,IMapTipProfessionParser,IMapTipEquipParser
    {
        public readonly Player Player=new Player(); public int Rank=1; public bool SkillAvailable=true,CanEquip=true;
        public IMapTipPlayer MainPlayer=>Player; public IMapTipSettings GameSettings=>this; public IMapTipProfessionParser ProfessionBaseInfoParser=>this; public IMapTipEquipParser EquipTypeInfoParser=>this;
        public int SkillPlanMaxCount=>2; public float PlayerHpRedDotThreshold=>.5f; public ISet<ItemType> EquipTypes=>new HashSet<ItemType>{ItemType.Sword};
        public string GetItemNameText(int id)=>id.ToString(); public MapTipProfessionInfo Get(Profession p)=>new ProfessionInfo(Rank);
        public bool IsSkillAvailableForProfession(int id,Profession p)=>SkillAvailable;
        int IMapTipEquipParser.CanEquip(Profession p,ItemType t,EquipPos slot)=>CanEquip?0:1;
        public EquipPos GetEquipPosByItemType(ItemType type)=>EquipPos.Weapon;
        public List<ItemType> GetSupportEquipTypeByProfession(EquipPos pos,Profession p)=>new List<ItemType>{ItemType.Sword};
    }
    sealed class ProfessionInfo : MapTipProfessionInfo {public ProfessionInfo(int rank){Rank=rank;}public override int Rank{get;}}
    sealed class Player : IMapTipPlayer
    {
        public readonly Dictionary<EquipPos,MapTipItem> Equipment=new Dictionary<EquipPos,MapTipItem>();
        public readonly Dictionary<int,List<MapTipItem>> Skills=new Dictionary<int,List<MapTipItem>>();
        public readonly List<MapTipItem> Items=new List<MapTipItem>(); public readonly Dictionary<int,ulong> Slots=new Dictionary<int,ulong>();
        public float Hp=1;public bool Cure,HasEquipmentItems,Equipped;
        public Profession Profession=>Profession.Zhanshi;public float HpPercent=>Hp;
        public event Action<Profession,Profession> OnProfessionChange; public event Action<Profession> OnProfessionPromote;
        public event Action<int,ItemType,int,ulong,ulong> OnSkillUpdate; public event Action<int,ItemType,int,int> OnSkillExchange;
        public event Action<EquipPos,ulong,ulong> OnEquipUpdate; public event Action<MapTipItem,long,object> OnItemCountUpdate;public event Action<float> OnHpUpdate;
        public bool TryGetEquip(EquipPos pos,out MapTipItem item)=>Equipment.TryGetValue(pos,out item);
        public bool HasItemByType(List<ItemType> types)=>HasEquipmentItems;
        public MapTipItem GetItem(ulong id)=>Items.SingleOrDefault(i=>(ulong)i.Id==id);public MapTipItem GetItemById(int id)=>Items.SingleOrDefault(i=>i.Id==id);
        public Dictionary<ItemType,List<MapTipItem>> GetEquipSkills(int plan)=>throw new NotSupportedException();
        public void GetSkillItems(int plan,List<MapTipItem> output){output.Clear();if(Skills.TryGetValue(plan,out var values))output.AddRange(values);}
        public IEnumerable<MapTipItem> FindItemsByType(ItemType type)=>Items.Where(i=>i.Info.ItemType==type);
        public Dictionary<int,ulong> GetSkillSlotData(int plan,ItemType type)=>Slots;
        public bool IsSkillAvailableForCurProfession(int id)=>true;public bool IsSkillEquippedInPlan(int id,int plan)=>Equipped;public bool HasCureItem()=>Cure;
    }
}
