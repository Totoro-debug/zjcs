using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureProperties;
using TreasureInfo=Zjcs.Official.TreasureProperties.TreasureInfo;
using D=Zjcs.Official.TreasurePanelData;
using P=Zjcs.Official.PartnersUI;
using Object=UnityEngine.Object;

public static partial class TreasurePanelRowsNativeValidation
{
    private sealed class ComparerSource:D.ITreasureElementComparerSource
    {
        public readonly Dictionary<int,int> Props=new Dictionary<int,int>(),Pieces=new Dictionary<int,int>();
        public int GetTreasureIdByPieceId(int id)=>Pieces[id];
        public int GetFirstLevelProp(int id)=>Props[id];
    }
    private static void CheckOriginalElementComparers()
    {
        var source=new ComparerSource();var rows=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-properties").text)["Treasures"];
        var metadata=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text)["Items"].ToDictionary(row=>(int)row["ClassId"]);
        var items=new List<D.PanelItem>{null};
        foreach(var row in rows){
            int id=(int)row["ClassId"],piece=(int)row["TreasurePieceId"];
            source.Props[id]=(int)row["LevelPropTypes"][0];source.Pieces[piece]=id;
            foreach(int itemId in new[]{id,piece}){
                var meta=metadata[itemId];
                items.Add(new D.PanelItem{Id=itemId,Count=itemId%17+1,Info=new D.PanelItemInfo{
                    ClassId=itemId,Quality=(D.Quality)(int)meta["Quality"],ItemType=(D.ItemType)(int)meta["ItemType"]},
                    State=itemId==id?new TreasureState{Active=id%3!=0,Star=id%7}:null});
            }
        }
        var trace=new List<string>();var expectedTrace=new List<string>();
        bool Upgrade(D.PanelItem item,bool merge,List<string> calls){calls.Add("upgrade:"+item.Id+":"+merge);return item.Id%3==0;}
        bool Awake(D.PanelItem item,bool merge,List<string> calls){calls.Add("awake:"+item.Id+":"+merge);return item.Id%5==0;}
        var actual=new D.OfficialTreasurePanelComparer(source){OnCheckUpgradeTreasure=(item,merge)=>Upgrade(item,merge,trace),OnCheckWakeUpTreasure=(item,merge)=>Awake(item,merge,trace)};
        var reference=new ElementComparerReference.TreasureComparer(source){OnCheckUpgradeTreasure=(item,merge)=>Upgrade(item,merge,expectedTrace),OnCheckWakeUpTreasure=(item,merge)=>Awake(item,merge,expectedTrace)};
        var random=new System.Random(91431);
        for(int i=0;i<items.Count;i++)foreach(int target in new[]{i,(i+1)%items.Count,random.Next(items.Count),0})foreach(bool reverse in new[]{false,true}){
            var x=items[i];var y=items[target];
            foreach(int kind in new[]{0,1,2}){
                trace.Clear();expectedTrace.Clear();
                int expected=kind==0?reference.TreasurePanelComparerQualityPriorityByIsReverse(x,y,reverse):kind==1?reference.TreasurePanelComparerPropPriorityByIsReverse(x,y,reverse):reference.TreasurePanelComparerLevelPriorityByIsReverse(x,y,reverse);
                int result=kind==0?actual.TreasurePanelComparerQualityPriorityByIsReverse(x,y,reverse):kind==1?actual.TreasurePanelComparerPropPriorityByIsReverse(x,y,reverse):actual.TreasurePanelComparerLevelPriorityByIsReverse(x,y,reverse);
                Require(result==expected&&trace.SequenceEqual(expectedTrace),"Original comparison result and exact qualification callback order: "+i+"/"+target+"/"+kind+"/"+reverse);
            }
        }
        actual.OnCheckUpgradeTreasure=null;actual.OnCheckWakeUpTreasure=null;
        reference.OnCheckUpgradeTreasure=null;reference.OnCheckWakeUpTreasure=null;
        foreach(var item in items.Take(25))Require(actual.TreasurePanelComparerQualityPriorityByIsReverse(item,items[2],false)==reference.TreasurePanelComparerQualityPriorityByIsReverse(item,items[2],false),"Unbound optional callbacks retain source false result.");
    }
    private static IEnumerator CheckElementList(OfflineMainlineProgressSession profile,OfflineTreasureCatalog rules,
        OfflineTreasureTipService tips,OfflineTreasureSlotService slots,OfflineTreasureIconServices icons,
        OfflineTreasureDetailConfiguration config,Canvas canvas,GameObject stage,IItemIconAttachmentManager attachments,
        OfflineTreasurePieceServices pieces,OfflinePartnerGiftRuntimeBindings commonBindings,OfflineHomeHudAssets hud,
        OfflineProfessionSoundHost sound,ITreasureSetServices setServices,IProfessionItemIconContext itemContext,string savePath)
    {
        var tables=OfflineTreasurePropertyCatalog.LoadDefault();
        var catalog=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text);
        var definitions=catalog["Items"].Where(row=>(int)row["ItemType"]==305).ToArray();
        var chosen=definitions.GroupBy(row=>(int)row["ElementType"]).Where(group=>group.Key!=0&&group.Key!=6)
            .SelectMany(group=>group.GroupBy(row=>(int)row["Quality"]).SelectMany(quality=>quality.Take(2))).Select(row=>(int)row["ClassId"]).ToArray();
        Require(profile.ApplyInventoryTransaction("element-list-seed",next=>{
            next.Player.Inventory.RemoveAll(row=>config.GetItem(row.ItemId)?.ItemType==305||config.GetItem(row.ItemId)?.ItemType==306);
            next.Player.CharacterProperties.Treasures.Clear();
            next.Player.CharacterProperties.TreasureSlots.Elements.Clear();
            for(int i=0;i<chosen.Length;i++){
                int id=chosen[i];
                if(i%3!=0){next.Player.Inventory.Add(new OfflineItemStack{ItemId=id,Count=1});next.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure{ClassId=id,Active=i%3==1,Star=i%3==1?1:0});}
                int piece=rules.GetTreasure(id).TreasurePieceId;
                if(piece>0){var fee=new OfflineTreasureCostRules(rules,x=>config.GetItem(x).Quality).GetMergeMaterials(id);
                    long amount=fee.TryGetValue(piece,out long count)?count+(i%2==0?2:-1):1;
                    if(amount>0)next.Player.Inventory.Add(new OfflineItemStack{ItemId=piece,Count=amount});}
            }
        }).IsApplied,"Seed multiple original elements, qualities, activation states and fragment requirements in the actual saved role.");
        icons.Synchronize();
        int equipped=chosen.First(id=>icons.GetItemById(id)!=null&&icons.GetState(icons.GetItemById(id)).Active);
        Require(slots.SetupTreasureSlot(equipped,0,"element-list-equip").IsApplied,"Equip one actual item before projecting the element list.");
        string label=null;
        var languages=JObject.Parse(File.ReadAllText(Path.Combine(Work,"element-language.json"))).Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
        var panel=new OfflineTreasurePanelServices(profile,rules,icons,(prefab,parent)=>throw new Exception("Pure metadata owner must not instantiate UI."));
        var service=new OfflineTreasureElementListServices(profile,tips,slots,icons,tables,panel,languages.ContainsKey,key=>label=key);
        var list=new TreasureElementList(service);
        var nativeRows=new List<GameObject>();var saveBefore=File.ReadAllBytes(savePath);
        foreach(int element in definitions.Select(row=>(int)row["ElementType"]).Distinct().Where(element=>element!=0&&element!=6)){
            list.CurrentElement=element;list.DefaultSortType=TreasureSortType.Prop;list.IsReverse=true;list.OnResetFilterSort();
            Require(list.SortType==TreasureSortType.Prop&&list.IsReverse&&label=="TreasureSortType.Prop","Reset preserves source reverse flag while restoring default type and label.");
            var source=list.GetSources();
            var expected=profile.Save.Player.Inventory.Where(row=>config.GetItem(row.ItemId)?.ItemType==305&&service.GetElement(row.ItemId)==element&&!service.IsTreasureInSlot(row.ItemId)).Select(row=>row.ItemId)
                .Concat(profile.Save.Player.Inventory.Where(row=>config.GetItem(row.ItemId)?.ItemType==306&&service.GetElement(row.ItemId)==element&&tips.Cultivation.PieceCanMerge(row.ItemId)).Select(row=>row.ItemId)).ToArray();
            Require(source.Select(row=>row.ItemInfo.ClassId).SequenceEqual(expected),"Original source enumeration excludes equipped bodies and insufficient fragments, preserving body-then-piece inventory order: "+element);
            Require(source.All(row=>ReferenceEquals(row.ItemData,icons.GetItemById(row.ItemInfo.ClassId))&&ReferenceEquals(row.ItemInfo,row.ItemData.Info)),"Element projection retains the actual item and metadata references.");
            Require(source.All(row=>ReferenceEquals(row.Data,tables.GetTreasure(service.GetItemType(row.ItemInfo.ClassId)==306?rules.GetTreasureIdByPieceId(row.ItemInfo.ClassId):row.ItemInfo.ClassId))),"Fragments use their original body property metadata.");
            var empty=new Dictionary<P.CommonFilterType,HashSet<object>>();Require(ReferenceEquals(list.SelectResult(source,empty),source),"No filters preserve the input list alias.");
            foreach(var sort in new[]{TreasureSortType.Quality,TreasureSortType.Prop})foreach(bool reverse in new[]{false,true}){
                list.SortType=sort;list.IsReverse=reverse;var sorted=new List<ShowMultiLayerItemInfo>(source);
                Require(ReferenceEquals(list.SortResult(sorted),sorted),"Original sort mutates and returns its input list.");
                var groups=list.OnRefreshContent(sorted);
                Require(groups.Mode==ShowMultiLayerContentMode.OneLayer&&groups.ResultsForOneLayer.SelectMany(group=>group.InfoList).SequenceEqual(sorted),"Groups retain source order and item references after sorting.");
                foreach(var group in groups.ResultsForOneLayer){
                    var first=group.InfoList[0];int body=service.GetItemType(first.ItemInfo.ClassId)==306?rules.GetTreasureIdByPieceId(first.ItemInfo.ClassId):first.ItemInfo.ClassId;
                    string key=sort==TreasureSortType.Quality?"Quality."+first.ItemInfo.Quality:"PropType."+(ProfessionPropertyType)tables.GetTreasure(body).LevelPropTypes[0];
                    Require(group.TypeText.Key==(languages.ContainsKey(key+"_For_Treasure")?key+"_For_Treasure":key),"Original treasure-specific title suffix falls back only when the language key is absent.");
                }
            }
            foreach(var quality in source.Select(row=>row.ItemInfo.Quality).Distinct()){
                var filter=new Dictionary<P.CommonFilterType,HashSet<object>>{{P.CommonFilterType.Quality,new HashSet<object>{(P.Quality)(int)quality}}};
                var filtered=list.SelectResult(source,filter);
                Require(filtered.Count>0&&filtered.SequenceEqual(source.Where(row=>row.ItemInfo.Quality==quality)),"Actual shared boxed-quality filter selects the source inventory correctly.");
                Require(!ReferenceEquals(filtered,source),"Active filter creates a new container while retaining item references.");
            }
            foreach(var prop in Enum.GetValues(typeof(P.PropFilterType)).Cast<P.PropFilterType>()){
                var filter=new Dictionary<P.CommonFilterType,HashSet<object>>{{P.CommonFilterType.PropType,new HashSet<object>{prop}}};
                var filtered=list.SelectResult(source,filter);
                Require(filtered.SequenceEqual(source.Where(row=>ElementComparerReference.EnumExt.PropTypeToPropFilterType((ProfessionPropertyType)((TreasureInfo)row.Data).LevelPropTypes[0])==prop)),"Property filter exactly matches the original first-property mapping, including nonempty results.");
            }
            Require(list.SelectResult(source,new Dictionary<P.CommonFilterType,HashSet<object>>{{P.CommonFilterType.Quality,new HashSet<object>()}}).Count==0,"Empty selected quality set filters out every item.");
            Require(list.SelectResult(source,new Dictionary<P.CommonFilterType,HashSet<object>>{{(P.CommonFilterType)999,new HashSet<object>()}}).SequenceEqual(source),"Unknown original filter categories do not remove items.");
            if(nativeRows.Count==0&&source.Count>=3){
                list.SortType=TreasureSortType.Quality;list.IsReverse=false;var sorted=list.SortResult(new List<ShowMultiLayerItemInfo>(source));
                var inactive=new GameObject("Inactive original element row injection",typeof(RectTransform));inactive.transform.SetParent(canvas.transform,false);inactive.SetActive(false);
                var root=Object.Instantiate(Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelTreasureSet"),inactive.transform,false);
                OfflineTreasureIconBinding.Bind(root,itemContext,icons,attachments,key=>languages.TryGetValue(key,out string value)?value:key,()=>hud.defaultFont);
                foreach(var actor in root.GetComponentsInChildren<MonoBehaviour>(true).OfType<ITreasureSetActor>())actor.ConfigureSet(setServices);
                foreach(var icon in root.GetComponentsInChildren<ItemIconTreasurePiece>(true))icon.Configure(pieces);
                foreach(var dot in root.GetComponentsInChildren<TreasureCanMergeRedDotItem>(true)){dot.Configure(pieces);((ProfessionPlayerUIBase)dot).Configure(commonBindings);}
                foreach(var click in root.GetComponentsInChildren<UIClickSound>(true))click.AkEvent.InstanceHost=sound;
                root.transform.SetParent(stage.transform,false);root.SetActive(true);
                var set=root.GetComponent<TreasureSet>();var cells=set.ItemSlot.GetComponentsInChildren<TreasureMultiLayerItem>(true);
                void Show(List<ShowMultiLayerItemInfo> values){
                    root.SetActive(false);root.SetActive(true);
                    for(int i=0;i<cells.Length;i++){
                        if(i<Math.Min(3,values.Count)){set.OnRefreshItem(cells[i].transform,values[i]);cells[i].gameObject.SetActive(true);}
                        else cells[i].gameObject.SetActive(false);
                    }
                }
                Show(sorted);yield return null;yield return null;Capture("03-element-quality-sorted-native-row");
                var qualityFilter=new Dictionary<P.CommonFilterType,HashSet<object>>{{P.CommonFilterType.Quality,new HashSet<object>{(P.Quality)(int)sorted.Last().ItemInfo.Quality}}};
                var selected=list.SelectResult(source,qualityFilter);list.SortType=TreasureSortType.Prop;list.IsReverse=true;list.SortResult(selected);
                Require(selected.Count>0,"Choose a populated source quality through the actual shared filter enum.");
                Show(selected);yield return null;yield return null;Capture("04-element-filtered-property-sorted-native-row");
                Require(cells.Where(cell=>cell.gameObject.activeSelf).Select(cell=>cell.ItemIcon.gameObject.activeSelf?cell.ItemIcon.myInfo.ClassId:cell.ItemIconPiece.myInfo.ClassId)
                    .SequenceEqual(selected.Take(3).Select(row=>row.ItemInfo.ClassId)),"Actual original native row renders the filtered and sorted item order.");
                nativeRows.Add(root);Object.Destroy(inactive);
            }
        }
        Require(saveBefore.SequenceEqual(File.ReadAllBytes(savePath)),"Element projections, filters, grouping, sorting and native read-only rows do not write the actual isolated save.");
        panel.Dispose();foreach(var root in nativeRows)Object.Destroy(root);yield return null;
    }
}
