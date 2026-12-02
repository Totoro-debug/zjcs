using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemSources;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using SourceType=Zjcs.Official.ItemSources.ItemSourceType;
using O=TreasureSourceRuleOriginal;
using U=TreasureSourceUiOriginal;

namespace Zjcs.Validation.TreasureSourceUI
{
    public static class TreasureSourceUIValidation
    {
        static int checks;
        static void Check(bool value,string message){checks++;if(!value)throw new InvalidOperationException(message);}
        sealed class Condition:IItemSourceCondition {
            readonly State state;readonly int id;public Condition(State state,int id){this.state=state;this.id=id;}
            public bool IsMet(IItemSourcePlayer player)=>state.Open(id);
        }
        sealed class State:IOfflineTreasureItemSourceServices,IItemSourcePlayer,IItemSourceTables,IItemSourceGachaTable
        {
            public OfflineItemSourceCatalog Catalog;
            public Dictionary<int,int> Pieces;
            public List<OfflineItemSourceGacha> Series;
            public readonly List<string> Calls=new List<string>(),Errors=new List<string>();
            public readonly List<OfflineItemSourceNavigation> Navigations=new List<OfflineItemSourceNavigation>();
            public string BroadcastKey;public object[] BroadcastArgs;
            public bool Available,MissingRegion,KnownNavigate=true,Block;
            public int Season;
            public IItemSourcePlayer Player=>this;
            public IItemSourceTables Tables=>this;
            public IItemSourceGachaTable Gachas=>this;
            public int ChestGachaItemId=>4010;
            public ArenaSeasonLimitedTreasureInfoParser Arena {get;set;}
            public bool HasItem(int id,long count){Calls.Add("has:"+id);return Available;}
            public bool RegionIsActived(int map,int region){Calls.Add("active:"+map+":"+region);return Available;}
            public bool IsArenaFunctionLimited=>!Available;
            public int ArenaAwardSeasonId=>Season;
            public ItemSourceFurnitureInfo GetFurniture(int id){Calls.Add("furniture");return new ItemSourceFurnitureInfo{ClassId=id};}
            public ItemSourceRegionInfo GetRegionByDropItemId(int id){
                Calls.Add("region:"+id);var region=Catalog.GetDropRegion(id);
                return MissingRegion||region==null?null:new ItemSourceRegionInfo{ClassId=region.MapClassId,Region=region.Region};
            }
            public IEnumerable<int> GetGachaIdsByTreasureId(int id){
                Calls.Add("gachas:"+id);int whole=Pieces.TryGetValue(id,out int value)?value:id;
                return Series.Where(row=>row.ChestGachaItems.Contains(whole)).Select(row=>row.ChestGachaId);
            }
            public bool IsConditionMet(int id,IItemSourcePlayer player)=>Open(id);
            public bool Open(int id){Calls.Add("open:"+id);return Available;}
            public bool IsTreasurePiece(int id){Calls.Add("piece-info:"+id);return Pieces.ContainsKey(id);}
            public int GetTreasureIdByPieceId(int id){Calls.Add("piece-whole:"+id);return Pieces.TryGetValue(id,out int value)?value:0;}
            public IEnumerable<OfflineItemSourceGacha> SortedGachas(){Calls.Add("sorted");return Series;}
            public bool IsBlockConditionMet(int id){Calls.Add("block:"+id);return Block;}
            public bool IsNavigateKeyDefined(string key){Calls.Add("navigate-key:"+key);return KnownNavigate;}
            public void Navigate(OfflineItemSourceNavigation data)=>Navigations.Add(data);
            public void Broadcast(string key,object[] args){BroadcastKey=key;BroadcastArgs=args;}
            public void ReportError(string method)=>Errors.Add(method);
        }
        sealed class Window:IWindowOperator {public GameObject Operator=>null;}
        static string Args(object[] args)=>string.Join("|",(args??Array.Empty<object>()).Select(arg=>arg is CultureTextArg text?text.KeyOrText:arg?.ToString()));
        static bool Same(OfflineItemSourceNavigation actual,U.NavigateData expected){
            if(actual.Type!=expected.Type)return false;
            if(expected.Param is U.ChestGachaPanelNavigateParam chest)
                return actual.HasChestParameters&&actual.ElementType==(int)chest.ElementType&&actual.ChestGachaId==chest.ChestGachaId
                    &&actual.SourceItemId==chest.SourceItemId&&ReferenceEquals(actual.WindowOperator,chest.WindowOperator);
            if(expected.Param is U.MapRegionNavigateParam region)return actual.MapClassId==region.MapClassId&&actual.MapRegion==region.MapRegion;
            if(expected.Param is U.NavigateKeyNavigateParam named)return actual.NavigateKey==named.NavigateKey;
            return !actual.HasChestParameters&&actual.WindowOperator==null&&actual.SourceItemId==0;
        }
        public static void Run()
        {
            try {
                string work=Environment.GetEnvironmentVariable("ZJCS_TREASURE_SOURCE_UI_OUTPUT");
                if(string.IsNullOrEmpty(work)||!File.Exists(Path.Combine(work,".zjcs-validation.json")))throw new InvalidOperationException("Use an owned source workspace.");
                var raw=(JObject)JObject.Parse(File.ReadAllText(Path.Combine(work,"treasure-source-raw-tables.json")))["tables"];
                var pairs=raw["treasure"].ToObject<ItemSourceTreasureInfo[]>();
                var state=new State{Catalog=OfflineItemSourceCatalog.LoadTreasures(),Pieces=pairs.ToDictionary(row=>row.TreasurePieceId,row=>row.ClassId)};
                state.Arena=new ArenaSeasonLimitedTreasureInfoParser(raw["arena_season_limited_treasure"].ToObject<ArenaSeasonLimitedTreasureInfo[]>(),pairs,state.ReportError);
                var rows=raw["treasure_gacha"].ToObject<List<JObject>>();rows.Sort((a,b)=>a.Value<int>("Order").CompareTo(b.Value<int>("Order")));
                state.Series=rows.Select(row=>new OfflineItemSourceGacha {ChestGachaId=row.Value<int>("ChestGachaId"),
                    ChestGachaItems=row["ChestGachaItems"].ToObject<int[]>(),Condition=new Condition(state,row.Value<int>("ChestGachaId"))}).ToList();
                var originalArena=new O.ArenaSeasonLimitedTreasureInfoParser(raw["arena_season_limited_treasure"].ToObject<O.ArenaSeasonLimitedTreasureInfo[]>(),raw["treasure"].ToObject<O.TreasureInfo[]>());
                var originalPlayer=new O.Player{ReadItem=state.HasItem,ReadRegion=state.RegionIsActived,ReadArenaLimit=()=>state.IsArenaFunctionLimited};
                var originalRegion=new O.MapRegionInfoParser{Read=id=>{var row=state.GetRegionByDropItemId(id);return row==null?null:new O.MapRegionInfo{ClassId=row.ClassId,Region=row.Region};}};
                O.Parsers.GameSettings.ChestGachaItemId=state.ChestGachaItemId;
                O.Parsers.Instance=new O.Parsers {FurnitureInfoParser=new O.FurnitureInfoParser{Read=id=>{var row=state.GetFurniture(id);return new O.FurnitureInfo{ClassId=row.ClassId};}},
                    MapRegionInfoParser=originalRegion,ArenaSeasonLimitedTreasureInfoParser=originalArena,
                    TreasureGachaInfoParser=new O.TreasureGachaInfoParser {ReadIds=id=>state.GetGachaIdsByTreasureId(id).ToList(),
                        Read=id=>new O.GachaInfo{Condition=new O.ICondition {Evaluate=player=>state.Open(id)}}}};
                var originalSources=new Dictionary<O.ItemSourceData,OfflineItemSourceCatalog.Entry>();
                U.ItemSourceDataManager.Instance=new U.ItemSourceDataManager {
                    Chest=new U.ItemSourceChestGachaAgent {Read=data=>Tuple.Create(originalSources[data].Type==SourceType.ElementChestGacha,originalSources[data].Element)},
                    Config=new U.ItemSourceConfigAgent {Read=data=>Tuple.Create(true,originalSources[data].Parameter)}};
                U.MeManager.MainPlayer=originalPlayer;U.Formula.ReadPiece=state.GetTreasureIdByPieceId;U.Diagnostics.OnError=state.ReportError;
                U.Parsers.Instance=new U.Parsers {ItemInfoParser=new U.ItemInfoParser{Read=id=>new U.ItemInfo{ItemType=state.IsTreasurePiece(id)?U.ItemType.TreasurePiece:U.ItemType.Other}},
                    MapRegionInfoParser=originalRegion,ArenaSeasonLimitedTreasureInfoParser=originalArena,NavigateInfoParser=new U.NavigateInfoParser{Has=state.IsNavigateKeyDefined},
                    TreasureGachaInfoParser=new U.TreasureGachaInfoParser {Read=()=>state.SortedGachas().Select(row=>new U.TreasureGachaInfo{ChestGachaId=row.ChestGachaId,
                        ChestGachaItems=row.ChestGachaItems.ToList(),Condition=new O.ICondition {Evaluate=player=>row.Condition.IsMet(state)}})}};
                var original=new Dictionary<SourceType,U.IClientItemSourceHandler>{
                    [SourceType.PreciousChestGacha]=new U.ClientItemSourcePreciousChestGachaHandler(),[SourceType.ElementChestGacha]=new U.ClientItemSourceElementChestGachaHandler(),
                    [SourceType.WorldExploreTreasure]=new U.ClientItemSourceWorldExploreTreasureHandler(),[SourceType.ArenaSeasonLimitedTreasure]=new U.ClientItemSourceArenaSeasonLimitedTreasureHandler(),
                    [SourceType.Navigate]=new U.ClientItemSourceNavigateHandler()};
                var bindings=new OfflineTreasureItemSourceBindings(state.Catalog,state);var owner=new Window();
                foreach(int variant in Enumerable.Range(0,4)){
                    state.Available=variant>0;state.Season=variant==1?0:variant==2?4:7;originalPlayer.ArenaAwardSeasonId=state.Season;
                    foreach(int id in state.Catalog.ItemIds){
                        var entries=state.Catalog.GetSources(id);state.Calls.Clear();
                        var actual=bindings.Sources(id);Check(actual.Count==entries.Count,"native source rows retain original sequence and duplicates");
                        for(int index=0;index<entries.Count;index++){
                            var entry=entries[index];var row=actual[index];var data=new O.ItemSourceData(id,entry.Type);originalSources[data]=entry;
                            var wrap=new U.ItemSourceDataWrap {SourceData=data,RequireCount=37};var handler=original[entry.Type];
                            var text=handler.GetDesc(wrap);bool limited=handler.IsSourceLimited(data,originalPlayer,out var reason);
                            Check(row.DescriptionKey==text.Key&&Args(row.DescriptionArguments)==Args(text.Args)&&row.Limited==limited
                                && (int)row.Type==(int)entry.Type,"original client description, translated arguments, type and limit: "+id);
                            row.BroadcastLimit();Check(state.BroadcastKey=="ItemInfoDialog.Limit."+reason.LimitCode&&Args(state.BroadcastArgs)==Args(reason.Args),"original captured limit message and season name");
                            state.Calls.Clear();state.Navigations.Clear();row.Navigate(owner,37);var calls=state.Calls.ToArray();state.Calls.Clear();
                            ((U.IItemSourceNavigable)handler).TryGetNavigateData(wrap,owner,out var navigation);
                            Check(calls.SequenceEqual(state.Calls),"original navigation condition order and first-match short circuit "+id);
                            Check(navigation.Type==OfflineItemSourceNavigateType.Exception?state.Navigations.Count==0:
                                state.Navigations.Count==1&&Same(state.Navigations[0],navigation),"original navigation parameters and owner "+id);
                            originalSources.Remove(data);
                        }
                    }
                }
                // An open row keeps its limit result, but navigation must not keep the earlier pool selection.
                int piece=state.Catalog.ItemIds.First(id=>state.Pieces.ContainsKey(id)&&state.Catalog.GetSources(id).Any(row=>row.Type==SourceType.PreciousChestGacha));
                var precious=bindings.Sources(piece).First(row=>row.Type==Zjcs.Official.ProfessionUI.ItemSourceType.PreciousChestGacha);
                state.Available=false;state.Navigations.Clear();precious.Navigate(owner,5);
                Check(state.Navigations.Single().Type==OfflineItemSourceNavigateType.ChestGachaPanel&&!state.Navigations.Single().HasChestParameters,"pool availability is read at click time; no open series uses original generic panel");
                state.KnownNavigate=false;state.Navigations.Clear();
                var activity=state.Catalog.ItemIds.First(id=>state.Catalog.GetSources(id).Any(row=>row.Type==SourceType.Navigate));
                bindings.Sources(activity).First(row=>row.Type==Zjcs.Official.ProfessionUI.ItemSourceType.Navigate).Navigate(owner,0);
                Check(state.Navigations.Count==0,"an absent original navigate key does not route to another panel");
                Debug.Log("TREASURE_SOURCE_UI_RUNTIME_PASSED: "+checks);
                File.WriteAllText(Path.Combine(work,"treasure-source-ui-result.json"),JsonConvert.SerializeObject(new{success=true,checks}));EditorApplication.Exit(0);
            }catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
        }
    }
}
