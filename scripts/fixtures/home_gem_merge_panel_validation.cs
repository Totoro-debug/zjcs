using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeGemMergeUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

public static partial class HomeGemMergeControlsValidation
{
    sealed class PanelServices:Services,IHomeGemMergePanelServices,IHomeGemMergeEquipmentPlayer,IHomeGemMergeCatalog
    {
        public readonly Dictionary<int,HomeGemMergeItemData> Gems=new Dictionary<int,HomeGemMergeItemData>();
        public readonly List<HomeGemMergeStack> Stock=new List<HomeGemMergeStack>();
        public readonly Dictionary<int,IHomeGemMergeItemInfo> Infos=new Dictionary<int,IHomeGemMergeItemInfo>();
        public readonly List<KeyValuePair<EquipPos,object>> Equipment=new List<KeyValuePair<EquipPos,object>>();
        public readonly Dictionary<object,List<KeyValuePair<int,int>>> Inlaid=new Dictionary<object,List<KeyValuePair<int,int>>>();
        public readonly List<string> Trace=new List<string>();
        public readonly Dictionary<int,HomeGemMergeRule> Rules=new Dictionary<int,HomeGemMergeRule>();
        public Func<HomeGemMergeAward,bool> Handler;
        public Action Complete;
        public HomeGemMergeRequest Request;
        public bool Limited,Available=true;
        public List<AwardData> Awards;
        public int[] Entities=Array.Empty<int>();
        public int HighRankGemMinRank=>8;public int MoneyId=>1;
        public bool MergeAllLimited=>Limited;public bool CanJumpEquipmentInlay=>true;
        public int GemCount=>Gems.Count;
        public IHomeGemMergeEquipmentPlayer Player=>this;public IHomeGemMergeCatalog Catalog=>this;
        public int MaxRank=>10;int IHomeGemMergeCatalog.LowRankGemRankLimit=>LowRankGemRankLimit;
        public HomeGemMergeRule Get(int rank)=>Rules.TryGetValue(rank,out var rule)?rule:null;
        public IReadOnlyCollection<HomeGemMergeStack> FindGemItems()=>Stock;
        public IEnumerable<KeyValuePair<EquipPos,object>> EquipManager=>Equipment;
        public IEnumerable<KeyValuePair<int,int>> GetInaidGemData(object equipment)=>Inlaid[equipment];
        public override HomeGemMergeItemData GetGemDataByIndex(int index){Trace.Add("gem:"+index);return Gems[index];}
        public IHomeGemMergeItemInfo GetItemInfo(int id)=>Infos[id];
        public HomeGemMergePartInfo GetGemPartInfo(int id)=>Infos.TryGetValue(id,out var info)?info.PartInfo:null;
        public void RegisterAwardHandler(Func<HomeGemMergeAward,bool> handler){Trace.Add("register");Handler=handler;}
        public void RemoveAwardHandler(Func<HomeGemMergeAward,bool> handler){Trace.Add("remove");if(Handler==handler)Handler=null;}
        public bool AwardManagerAvailable=>Available;
        public void SortAwards(List<AwardData> awards){Trace.Add("sort");Awards=awards;}
        public void Merge(HomeGemMergeRequest request,Action succeeded){Trace.Add("merge");Request=request;Complete=succeeded;}
        public void MergeAll(Action succeeded){Trace.Add("merge-all");Complete=succeeded;}
        public void ShowAwards(List<AwardData> awards,bool mergeItems,Action<ItemIconGem> bindIcon){Require(ReferenceEquals(awards,Awards),"Present exact intercepted awards.");Trace.Add("awards:"+mergeItems);}
        public void ShowError(int error){Trace.Add("error:"+error);}
        public int FurnaceMapClassId=>12;public int FurnaceEntityClassId=>199;
        public IEnumerable<int> GetFurnaceEntityIds(int map,int entity){Trace.Add("entities:"+map+":"+entity);return Entities;}
        public void Navigate(int map,int id,Action<HomeGemMergeNavigateResult> completed){Trace.Add("navigate:"+map+":"+id);completed(new HomeGemMergeNavigateResult{IsSuccess=false,TipMsg="blocked"});}
        public bool IsValidNavigationTip(string text){Trace.Add("tip-check:"+text);return !string.IsNullOrEmpty(text);}
        public void BroadcastNavigationTip(string text){Trace.Add("tip:"+text);}
    }
    static Info GemInfo(int id,int level,int type,int season)
    {
        var info=new Info{ClassId=id,Rank=level,LimitRank=season};
        info.PartInfo=new HomeGemMergePartInfo{GemType=type,Rank=season,ItemInfo=info};return info;
    }
    static void PanelChecks(GameObject root)
    {
        var panel=root.AddComponent<GemMergePanel>();var service=new PanelServices();panel.Configure(service);
        panel.ListPanel=root.AddComponent<GemMergePanelListPanel>();panel.ListPanel.Configure(service);
        panel.StateSwitcher=WorldStateSwitcher<int>.FromBindings(root,Array.Empty<IWorldStateConfig>());
        panel.PanelStateSwitcher=WorldStateSwitcher<GemMergePanel.PanelState>.FromBindings(root,Array.Empty<IWorldStateConfig>());
        service.Rule.AllRequireCount=3;
        for(int i=1;i<=3;i++)service.Gems.Add(i,new HomeGemMergeItemData{Index=i,ClassId=100+i,Info=GemInfo(100+i,2,1,1),EquipPos=EquipPos.Boot,IsEquiped=i==1});
        Call(panel,"OnMergeBtnClick");Require(service.Trace.SequenceEqual(new[]{"error:1135"}),"Empty selection sends only original error.");
        service.Trace.Clear();panel.ListPanel.SelectedItems.Add(2);Call(panel,"OnMergeBtnClick");
        Require(service.Trace.SequenceEqual(new[]{"gem:2","error:1135"})&&service.Complete==null,"Insufficient selection never submits request.");
        panel.ListPanel.SelectedItems.Clear();panel.ListPanel.SelectedItems.AddRange(new[]{1,3,2});service.Trace.Clear();
        Call(panel,"OnMergeBtnClick");Require(service.Request.MainGemData==service.Gems[1]&&service.Request.GemClassIds.SequenceEqual(new[]{101,103,102}),"Submit original main identity and selected class order.");
        Require(service.Trace.SequenceEqual(new[]{"gem:1","gem:1","gem:3","gem:2","merge"}),"Original lookup and request order.");
        Require(!(bool)Call(panel,"HandleAward",new HomeGemMergeAward{IsGemMerge=false}),"Unrelated awards pass through untouched.");
        var awards=new List<AwardData>{new AwardData{AwardId=103,Amount=1}};
        Require((bool)Call(panel,"HandleAward",new HomeGemMergeAward{IsGemMerge=true,DataList=awards}),"Intercept only merge awards.");
        panel.StateSwitcher.SetState(3);service.Complete();Require(panel.StateSwitcher.State==0&&service.Trace.TakeLast(2).SequenceEqual(new[]{"sort","awards:True"}),"Awards sorted before completion; completion resets center then opens result.");
        service.Trace.Clear();Call(panel,"OnMergeAllBtnClick");Require(service.Trace.SequenceEqual(new[]{"merge-all"}),"Batch request waits for completion.");
        Call(panel,"HandleAward",new HomeGemMergeAward{IsGemMerge=true,DataList=awards});service.Complete();Require(service.Trace.TakeLast(2).SequenceEqual(new[]{"sort","awards:False"}),"Batch result preserves no-merge reward option.");
        service.Gems.Clear();service.Trace.Clear();Call(panel,"OnMergeAllBtnClick");Require(service.Trace.Count==0,"Empty gem collection sends no batch request.");
        Call(panel,"OnDisable");Require(service.Trace.SequenceEqual(new[]{"remove"}),"Disable removes original reward handler.");
        service.Available=false;service.Trace.Clear();Call(panel,"OnDisable");Require(service.Trace.Count==0,"Disable tolerates absent award owner.");
        service.Entities=new[]{43,21};Call(panel,"OnNpcGoBtnClick");Require(service.Trace.SequenceEqual(new[]{"entities:12:199","navigate:12:43","tip-check:blocked","tip:blocked"}),"Navigate first original furnace entity and report valid failure tip.");
        service.Trace.Clear();Call(panel,"NavigateCallBack",new HomeGemMergeNavigateResult{IsSuccess=true,TipMsg="ignored"});Require(service.Trace.Count==0,"Successful navigation short-circuits tip lookup.");
        panel.ListPanel.SelectedItems.Clear();panel.RefreshCenterUI();Require(panel.StateSwitcher.State==0&&panel.PanelStateSwitcher.State==GemMergePanel.PanelState.Normal,"Empty center returns to original normal state.");
        var random=new System.Random(99173);var reference=new OriginalGemCost(service);
        for(int iteration=0;iteration<600;iteration++){
            service.Stock.Clear();service.Infos.Clear();service.Equipment.Clear();service.Inlaid.Clear();service.Rules.Clear();
            for(int rank=1;rank<=10;rank++)if(rank!=9)service.Rules.Add(rank,new HomeGemMergeRule{AllRequireCount=random.Next(2,5),CostMoney=random.Next(0,100000)});
            for(int type=0;type<3;type++)for(int season=0;season<2;season++)for(int rank=0;rank<=9;rank++){
                int id=type*1000+season*100+rank+1;var info=GemInfo(id,rank,type,season);service.Infos.Add(id,info);
                service.Stock.Add(new HomeGemMergeStack{Info=info,Count=random.Next(0,70)});
                if(random.Next(3)==0){object equip=new object();service.Equipment.Add(new KeyValuePair<EquipPos,object>(EquipPos.Boot,equip));service.Inlaid.Add(equip,new List<KeyValuePair<int,int>>{new KeyValuePair<int,int>(0,id),new KeyValuePair<int,int>(1,-1)});}
            }
            var stockBefore=service.Stock.Select(stack=>stack.Count).ToArray();
            Require((long)Call(panel,"CalcMergeAllGemCost")==reference.Cost(),"Verbatim original batch cost, mixed types/seasons/holes/inlaid: "+iteration);
            Require(service.Stock.Select(stack=>stack.Count).SequenceEqual(stockBefore),"Cost preview does not consume inventory.");
        }
    }
}
