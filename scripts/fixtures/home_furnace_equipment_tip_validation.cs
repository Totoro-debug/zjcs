using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeFurnaceIndicators;
using Zjcs.Official.ProfessionUI;

public static partial class HomeFurnaceIndicatorsValidation
{
    sealed class SplitInfo:IProfessionItemInfo
    {
        public int Type;public int ClassId{get;set;}public string Icon=>"";public string IconEffect=>"";public Quality Quality=>default;public bool CanOverlap=>false;public object GetFakeIcon()=>null;
    }
    sealed class SplitItem:IProfessionItemData
    {
        public ulong Index;public long Score;public bool Locked;public SplitInfo Value;
        public int Id=>Value.ClassId;public long Count=>1;public IProfessionItemInfo Info=>Value;public Quality GetQuality()=>default;public bool CanExpire()=>false;
    }
    sealed class SplitServices:IFurnaceEquipmentSplitServices
    {
        public event Action<IProfessionItemData,long,object> OnItemCountUpdate;
        public event Action<int,ulong,ulong> OnEquipUpdate;
        public event Action<IDictionary<int,long>> OnSplitItem;
        public event Action<ulong,bool> OnEquipLockedUpdate;
        public int Profession{get;set;}public IReadOnlyList<int> EquipTypes{get;set;}=Array.Empty<int>();
        public int EquipSplitRedDotThreshold{get;set;}public readonly HashSet<int> Equipable=new HashSet<int>();
        public readonly Dictionary<int,List<IProfessionItemData>> Items=new Dictionary<int,List<IProfessionItemData>>();
        public readonly Dictionary<int,IProfessionItemData> Worn=new Dictionary<int,IProfessionItemData>();
        public int FunctionLimited,InventoryHandlers,EquipHandlers,SplitHandlers,LockHandlers;
        public IReadOnlyList<int> BlueDotSplitTypes{get;set;}=Array.Empty<int>();
        public int TreasurePieceItemType{get;set;}public bool TreasurePieceCanSplit;
        public List<IProfessionItemData> BlueDotItems=new List<IProfessionItemData>();
        public readonly HashSet<ulong> SplitableBlueDotItems=new HashSet<ulong>();
        public readonly List<string> SplitTrace=new List<string>();
        public bool HasTreasurePieceCanSplit{get{SplitTrace.Add("treasure");return TreasurePieceCanSplit;}}
        public int EquipPositionForType(int type)=>type+100;
        public bool IsFunctionLimited(int function)=>function==87&&FunctionLimited!=0;
        public int ItemType(IProfessionItemInfo info)=>((SplitInfo)info).Type;
        public IReadOnlyCollection<IProfessionItemData> FindEquipmentByType(int type)=>Items.TryGetValue(type,out var values)?values:new List<IProfessionItemData>();
        public bool TryGetEquipped(int pos,out IProfessionItemData item)=>Worn.TryGetValue(pos,out item);
        public bool IsEquipLocked(ulong index)=>Items.Values.SelectMany(value=>value).Cast<SplitItem>().Single(item=>item.Index==index).Locked;
        public ulong ItemIndex(IProfessionItemData item)=>((SplitItem)item).Index;
        public long EquipScore(IProfessionItemData item,out long bless){bless=item==null?0:((SplitItem)item).Score/10;return item==null?0:((SplitItem)item).Score;}
        public int CanEquip(int profession,int type,int pos)=>Equipable.Contains(type)&&pos==EquipPositionForType(type)?0:1;
        public IReadOnlyCollection<IProfessionItemData> FindBlueDotSplitItems(){SplitTrace.Add("items");return BlueDotItems;}
        public bool CanSplitBlueDotItem(IProfessionItemData item){SplitTrace.Add("split:"+item.Id);return SplitableBlueDotItems.Contains(ItemIndex(item));}
        public void Inventory(IProfessionItemData item)=>OnItemCountUpdate?.Invoke(item,0,null);
        public void Equip()=>OnEquipUpdate?.Invoke(0,0,0);public void Split()=>OnSplitItem?.Invoke(new Dictionary<int,long>());public void Lock()=>OnEquipLockedUpdate?.Invoke(0,true);
        public int Subscribers=>(OnItemCountUpdate?.GetInvocationList().Length??0)+(OnEquipUpdate?.GetInvocationList().Length??0)+(OnSplitItem?.GetInvocationList().Length??0)+(OnEquipLockedUpdate?.GetInvocationList().Length??0);
    }
    static bool OriginalSplitDecision(SplitServices owner)
    {
        int count=0;if(owner.IsFunctionLimited(87))return false;
        foreach(int type in owner.EquipTypes){int pos=owner.EquipPositionForType(type);var items=owner.FindEquipmentByType(type);bool can=owner.CanEquip(owner.Profession,type,pos)==0;
            if(!owner.TryGetEquipped(pos,out var worn)&can)return false;
            long wornScore=owner.EquipScore(worn,out long bless);
            foreach(SplitItem item in items){ulong id=owner.ItemIndex(item);if((worn==null||id!=owner.ItemIndex(worn))&&!owner.IsEquipLocked(id)&&(!can||owner.EquipScore(item,out bless)<wornScore))count++;}
        }
        return count>=owner.EquipSplitRedDotThreshold;
    }
    static void CheckEquipmentSplitNode()
    {
        var node=new TipDotEquipSplitConditionNode();var owner=new SplitServices();var manager=new Manager();
        node.EquipmentSplit=owner;node.NodeManager=manager;node.IsActive=true;var random=new System.Random(172901);
        for(int n=0;n<2000;n++){
            owner.FunctionLimited=random.Next(8)==0?1:0;owner.EquipSplitRedDotThreshold=random.Next(0,6);owner.Equipable.Clear();owner.Items.Clear();owner.Worn.Clear();owner.EquipTypes=Enumerable.Range(0,random.Next(1,7)).ToArray();
            foreach(int type in owner.EquipTypes){if(random.Next(4)!=0)owner.Equipable.Add(type);var rows=new List<IProfessionItemData>();for(int j=0;j<random.Next(0,8);j++)rows.Add(new SplitItem{Index=(ulong)(type*100+j+1),Score=random.Next(0,400),Locked=random.Next(5)==0,Value=new SplitInfo{Type=type,ClassId=type*100+j+1}});owner.Items[type]=rows;if(random.Next(4)!=0)owner.Worn[owner.EquipPositionForType(type)]=new SplitItem{Index=(ulong)(type*100+99),Score=random.Next(0,400),Value=new SplitInfo{Type=type,ClassId=type*100+99}};}
            Require(node.CheckShowTip()==OriginalSplitDecision(owner),"Official split-tip scoring and gate order case "+n);
        }
        owner.EquipTypes=new[]{1};owner.Equipable.Add(1);owner.Items[1]=new List<IProfessionItemData>{new SplitItem{Index=101,Score=1,Value=new SplitInfo{Type=1,ClassId=101}}};owner.Worn.Clear();Require(!node.CheckShowTip(),"Missing worn equipment on an equipable slot returns false immediately.");
        node.Init();Require(owner.Subscribers==4,"All four original split listeners attach.");manager.Dirty.Clear();owner.Inventory(new SplitItem{Index=201,Value=new SplitInfo{Type=1,ClassId=201}});Require(manager.Dirty.Contains(node),"Equipment inventory event marks tip dirty.");manager.Dirty.Clear();owner.Inventory(new SplitItem{Index=202,Value=new SplitInfo{Type=2,ClassId=202}});Require(!manager.Dirty.Contains(node),"Unrelated item-type updates are ignored.");manager.Dirty.Clear();owner.Inventory(null);Require(!manager.Dirty.Contains(node),"Null item count updates are ignored.");owner.Equip();owner.Split();owner.Lock();Require(manager.Dirty.Contains(node),"Equip, split and lock events mark tip dirty.");node.Release();Require(owner.Subscribers==0&&manager.Dirty.Count==0,"Release removes original listeners and graph dirty state.");
        var clone=(TipDotEquipSplitConditionNode)node.Clone();Require(clone.EquipmentSplit==null&&clone.NodeManager==null,"Cloned config does not retain player/manager bindings.");
    }
    static SplitItem BlueDotItem(ulong index,int type)=>new SplitItem{Index=index,Value=new SplitInfo{Type=type,ClassId=(int)index}};
    static void CheckItemSplitNode()
    {
        var owner=new SplitServices{TreasurePieceItemType=99,BlueDotSplitTypes=new[]{1,99}};
        owner.BlueDotItems.Add(BlueDotItem(701,99));owner.BlueDotItems.Add(BlueDotItem(702,1));owner.BlueDotItems.Add(BlueDotItem(703,1));
        var services=new Services{EquipmentSplit=owner};var manager=new Manager();
        var node=new TipDotItemSplitConditionNode{Services=services,NodeManager=manager,IsActive=true};node.Init();
        owner.TreasurePieceCanSplit=true;Require(node.CheckShowTip(),"Treasure-piece group strategy enables the original split hint.");
        Require(string.Join(",",owner.SplitTrace)=="items,treasure","The original inventory query precedes the treasure-piece group check.");
        owner.SplitTrace.Clear();owner.TreasurePieceCanSplit=false;
        Require(!node.CheckShowTip(),"Items outside both original split strategies remain hidden.");
        Require(string.Join(",",owner.SplitTrace)=="items,treasure,split:702,split:703","Treasure pieces are excluded and ordinary strategy checks preserve inventory order.");
        owner.SplitTrace.Clear();owner.SplitableBlueDotItems.Add(703);
        Require(node.CheckShowTip()&&string.Join(",",owner.SplitTrace)=="items,treasure,split:702,split:703","The first successful original item strategy shows the hint.");
        manager.Dirty.Clear();services.InventoryChanged(BlueDotItem(704,1));Require(manager.Dirty.Contains(node),"Blue-dot item-count changes dirty the graph node.");
        manager.Dirty.Clear();services.InventoryChanged(BlueDotItem(705,2));Require(!manager.Dirty.Contains(node),"Unrelated item-count changes leave the graph node clean.");
        node.Release();Require(services.InventorySubscribers==0&&manager.Dirty.Count==0,"Item split node releases its inventory listener.");
        var clone=(TipDotItemSplitConditionNode)node.Clone();Require(clone.Services==null&&clone.NodeManager==null,"Cloned item split config does not retain scene services.");
    }
}
