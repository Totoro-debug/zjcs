using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeFurnaceIndicators;
using ItemType=Zjcs.Official.TreasurePanelData.ItemType;

public static partial class HomeFurnaceIndicatorsValidation
{
    static int checks,errors;
    static void Require(bool value,string message){checks++;if(!value)throw new InvalidOperationException(message);}
    static void Log(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    sealed class Item:IProfessionItemData,IProfessionItemInfo {
        public int Id=>322;public long Count=>1;public IProfessionItemInfo Info=>this;public Quality GetQuality()=>default;public bool CanExpire()=>false;
        public int ClassId=>Id;public string Icon=>"";public string IconEffect=>"";public Quality Quality=>default;public bool CanOverlap=>true;public object GetFakeIcon()=>null;
    }
    sealed class Recipe:ICookingViewRecipe {
        public int Id{get;set;} public long Count=>1;public int Type{get;set;}public IReadOnlyDictionary<int,long> Materials=>new Dictionary<int,long>();
        public bool Make,Limited;
        public bool IsLimit(ICookingViewPlayer player)=>Limited;public long CalcCanMakeCount(ICookingViewPlayer player)=>Make?1:0;public bool CanMake(ICookingViewPlayer player)=>Make;public float RecoveryPercent(ICookingViewPlayer player)=>.5f;
    }
    sealed class Release:IDisposable{public Action Action;public void Dispose(){Action?.Invoke();Action=null;}}
    sealed class Services:IFurnaceEquipmentTipServices,IFurnaceGemTipScope,ICookingViewPlayer,ICookingViewCatalog,ICookingNewMarkManager {
        public bool HasFurnace{get;set;} public bool GemManagerAvailable{get;set;} public bool CanMergeState{get;set;}public bool GemMergeLimited{get;set;}public bool InlayLimited{get;set;}
        public long CookingRecoveryCountThreshold=>10;public ICookingViewPlayer Player=>this;public ICookingViewCatalog Catalog=>this;public ICookingNewMarkManager NewMarks=>this;
        public UnityEvent OnCanMergeStateChanged{get;}=new UnityEvent();public readonly List<string> Trace=new List<string>();
        public IFurnaceGemTipScope GemScope=>GemManagerAvailable?this:null;
        public IFurnaceEquipmentSplitServices EquipmentSplit{get;set;}
        public readonly Recipe Recovery=new Recipe{Id=1,Type=0};public readonly Recipe Buff=new Recipe{Id=2,Type=1};
        public readonly List<IProfessionItemData> Formula=new List<IProfessionItemData>();public readonly HashSet<int> New=new HashSet<int>();
        public bool EmptyRecovery;public long RecoveryStock;public int InventorySubscribers;public Action NewChanged;
        public int ItemType(IProfessionItemInfo info)=>info is SplitInfo split?split.Type:(int)Zjcs.Official.TreasurePanelData.ItemType.CookingFormula;
        public void GetUnlockedCookingByEffectType(int type,ICookingViewPlayer player,ref List<ICookingViewRecipe> recipes){Trace.Add("recipes:"+type);recipes.Clear();if(type==0&&!EmptyRecovery)recipes.Add(Recovery);if(type==1)recipes.Add(Buff);}
        public IDisposable SubscribeNewMarks(Action changed){NewChanged+=changed;return new Release{Action=()=>NewChanged-=changed};}
        public void ShowWeaponInlay(bool withoutTabGroup,bool hideRedDot){Trace.Add("inlay:"+withoutTabGroup+":"+hideRedDot);}
        public long GetItemAmount(int id)=>RecoveryStock;
        Action<IProfessionItemData,long,object> inventoryChanged;
        public event Action<IProfessionItemData,long,object> OnItemCountUpdate {add{InventorySubscribers++;inventoryChanged+=value;}remove{InventorySubscribers--;inventoryChanged-=value;}}
        public void InventoryChanged(IProfessionItemData item)=>inventoryChanged?.Invoke(item,0,null);
        public bool CanGetItemFromMapLocation(object location)=>false;
        public IReadOnlyCollection<IProfessionItemData> FindItemsByItemType(ItemType type){Trace.Add("inventory:"+type);return Formula;}
        public IReadOnlyDictionary<int,int> Formula2CookingLookup{get;}=new Dictionary<int,int>{{322,2}};
        public ICookingViewRecipe Get(int id)=>id==1?Recovery:Buff;
        public bool TryGet(int id,out ICookingViewRecipe recipe){recipe=Get(id);return true;}
        public void GetUnlockedCooking(ICookingViewPlayer player,ref List<ICookingViewRecipe> recipes){recipes.Clear();recipes.Add(Recovery);recipes.Add(Buff);}
        public int GetBestUnlockedRecoveryCookingId(ICookingViewPlayer player)=>1;
        public void RemoveNewMark(int id)=>New.Remove(id);public bool IsNew(int id){Trace.Add("new:"+id);return New.Contains(id);}
    }
    sealed class Manager:ITipDotNodeManager {
        public Action OnAddScopeDataCollector{get;set;}public Action OnRemoveScopeDataCollector{get;set;}
        public readonly HashSet<TipDotConditionNodeBase> Dirty=new HashSet<TipDotConditionNodeBase>();
        public TipDotNodeBase FindNodeOrCreate(TipDotNodeKey key)=>throw new InvalidOperationException("No graph expansion in node checks.");
        public TipDotNodeBase FindNode(TipDotNodeKey key)=>throw new InvalidOperationException("No graph expansion in node checks.");
        public void AddDirtyConditionNode(TipDotConditionNodeBase node)=>Dirty.Add(node);public void RemoveDirtyConditionNode(TipDotConditionNodeBase node)=>Dirty.Remove(node);
    }
    static void CheckNodes(Services services)
    {
        var manager=new Manager();
        var make=new TipDotCookingMakeConditionNode{Services=services,NodeManager=manager,CookingEffectTypes=new List<CookingType>{CookingType.Recovery,CookingType.Buff}};
        var learn=new TipDotCookingFormulaLearnConditionNode{Services=services,NodeManager=manager};
        var fresh=new TipDotHasNewCookingConditionNode{Services=services,NodeManager=manager,EffectType=new List<CookingType>{CookingType.Recovery,CookingType.Buff}};
        var newer=new TipDotNewCookingConditionNode{Services=services,NodeManager=manager,EffectType=new List<CookingType>{CookingType.Recovery,CookingType.Buff}};
        var gem=new TipDotGemCanMergeConditionNode{Services=services,NodeManager=manager};
        TipDotConditionNodeBase[] nodes={make,learn,fresh,newer,gem};
        foreach(var node in nodes){node.IsActive=true;node.Init();}
        Require(services.InventorySubscribers==2&&services.NewChanged.GetInvocationList().Length==2,"Original graph inventory and new-mark subscription ownership.");
        manager.Dirty.Clear();services.InventoryChanged(null);Require(manager.Dirty.Contains(make)&&!manager.Dirty.Contains(learn),"Formula node ignores null updates while production refreshes.");
        manager.Dirty.Clear();services.InventoryChanged(new Item());Require(manager.Dirty.Contains(make)&&manager.Dirty.Contains(learn),"Formula item update refreshes both original nodes.");
        manager.Dirty.Clear();services.NewChanged();Require(manager.Dirty.SetEquals(new TipDotConditionNodeBase[]{fresh,newer}),"New-mark event dirties both original node types.");
        for(int mask=0;mask<128;mask++){
            services.RecoveryStock=(mask&1)!=0?10:9;services.Recovery.Make=(mask&2)!=0;services.Buff.Make=(mask&4)!=0;
            services.HasFurnace=(mask&8)!=0;services.Formula.Clear();if((mask&16)!=0)services.Formula.Add(new Item());services.Buff.Limited=(mask&32)!=0;
            services.GemManagerAvailable=(mask&64)!=0;services.GemMergeLimited=(mask&1)!=0;services.CanMergeState=(mask&2)!=0;
            Require(make.CheckShowTip()==(services.RecoveryStock<10&&services.Recovery.Make||services.Buff.Make),"Graph production threshold and fallback.");
            Require(learn.CheckShowTip()==(services.HasFurnace&&services.Formula.Count>0&&services.Buff.Limited),"Graph formula qualification.");
            Require(gem.CheckShowTip()==(!services.GemMergeLimited&&services.GemManagerAvailable&&services.CanMergeState),"Graph gem scope qualification.");
            services.EmptyRecovery=(mask&4)!=0;services.New.Clear();if((mask&8)!=0)services.New.Add(2);
            Require(fresh.CheckShowTip()==(!services.EmptyRecovery&&services.New.Contains(2)),"Graph new recipe short circuit.");
            Require(newer.CheckShowTip()==fresh.CheckShowTip(),"Both original new recipe graph node classes agree.");
        }
        var clone=(TipDotCookingMakeConditionNode)make.Clone();Require(clone.NodeManager==null&&!ReferenceEquals(make.CookingEffectTypes,clone.CookingEffectTypes),"Clone only original config; keep scene services unbound.");
        clone.CookingEffectTypes.Clear();Require(make.CookingEffectTypes.Count==2,"Cloned effect list is independent.");
        var freshClone=(TipDotHasNewCookingConditionNode)fresh.Clone();freshClone.EffectType.Clear();Require(fresh.EffectType.Count==2&&freshClone.NodeManager==null,"Clone new-mark list without runtime subscriptions.");
        services.GemManagerAvailable=true;manager.Dirty.Clear();manager.OnAddScopeDataCollector();manager.Dirty.Clear();services.OnCanMergeStateChanged.Invoke();Require(manager.Dirty.Contains(gem),"Scope addition binds original gem state listener.");
        manager.OnRemoveScopeDataCollector();manager.Dirty.Clear();services.OnCanMergeStateChanged.Invoke();Require(!manager.Dirty.Contains(gem),"Scope removal unbinds gem state listener.");
        foreach(var node in nodes)node.Release();
        Require(services.InventorySubscribers==0&&services.NewChanged==null&&manager.OnAddScopeDataCollector==null&&manager.OnRemoveScopeDataCollector==null&&manager.Dirty.Count==0,"All original graph subscriptions and dirty registrations release.");
    }
    public static void Run(){GameObject root=null;Application.logMessageReceived+=Log;
        try{
            root=new GameObject("Inactive original furnace indicator checks");root.SetActive(false);var services=new Services();
            var cooking=root.AddComponent<CookingEntryRedDotItem>();cooking.Services=services;
            var formula=root.AddComponent<CookingFormulaLearnableRedDotItem>();formula.Services=services;
            var fresh=root.AddComponent<CookingEntryNewMarkItem>();fresh.Services=services;
            var gem=root.AddComponent<GemCanMergeRedDotItem>();gem.Services=services;
            var inlay=root.AddComponent<GemInlayGo>();inlay.Services=services;
            cooking.CookingEffectTypes=new List<CookingType>{CookingType.Recovery,CookingType.Buff,CookingType.Prop};
            for(int mask=0;mask<128;mask++)foreach(long stock in new[]{0L,9L,10L,11L}){
                services.RecoveryStock=stock;services.Recovery.Make=(mask&1)!=0;services.Buff.Make=(mask&2)!=0;
                Require(cooking.ShowRedDot()==(stock<10&&services.Recovery.Make||services.Buff.Make),"Original recovery threshold and buff fallback "+mask+":"+stock);
                services.HasFurnace=(mask&4)!=0;services.Formula.Clear();if((mask&8)!=0)services.Formula.Add(new Item());services.Buff.Limited=(mask&16)!=0;
                Require(formula.ShowRedDot()==(services.HasFurnace&&services.Formula.Count>0&&services.Buff.Limited),"Original learned recipe and furniture gates "+mask);
                services.GemManagerAvailable=(mask&32)!=0;services.CanMergeState=(mask&64)!=0;
                foreach(bool limited in new[]{false,true}){services.GemMergeLimited=limited;Require(gem.ShowRedDot()==(!limited&&services.GemManagerAvailable&&services.CanMergeState),"Original gem owner/qualification short circuit");}
            }
            fresh.EffectType=new List<CookingType>{CookingType.Recovery,CookingType.Buff};services.New.Clear();services.New.Add(2);services.EmptyRecovery=true;services.Trace.Clear();
            Require(!fresh.ShowRedDot()&&services.Trace.Count==1&&services.Trace[0]=="recipes:0","Original new mark stops at first empty effect type.");
            services.EmptyRecovery=false;services.Trace.Clear();Require(fresh.ShowRedDot()&&string.Join(",",services.Trace)=="recipes:0,new:1,recipes:1,new:2","Original effect and new-mark iteration order.");
            services.New.Clear();Require(!fresh.ShowRedDot(),"No new unlocked recipe hides the mark.");
            cooking.CookingEffectTypes=new List<CookingType>{CookingType.Prop};Require(!cooking.ShowRedDot(),"Permanent-property recipes do not enable entry production hint.");
            foreach(bool limited in new[]{false,true}){services.InlayLimited=limited;services.Trace.Clear();typeof(GemInlayGo).GetMethod("OnGoInlayPanel",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(inlay,null);Require(limited?services.Trace.Count==0:string.Join(",",services.Trace)=="inlay:True:True","Original weapon inlay dispatch flags and qualification.");}
            CheckNodes(services);
            CheckEquipmentSplitNode();
            CheckItemSplitNode();
            UnityEngine.Object.DestroyImmediate(root);Require(errors==0,"No Unity errors in decision checks and cleanup.");Application.logMessageReceived-=Log;
            Debug.Log("HOME_FURNACE_INDICATORS_PASSED: "+checks);EditorApplication.Exit(0);
        }catch(Exception error){if(root)UnityEngine.Object.DestroyImmediate(root);Application.logMessageReceived-=Log;Debug.LogException(error);EditorApplication.Exit(1);}
    }
}
