using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Official.ItemSources;
using O=TreasureSourceRuleOriginal;

namespace Zjcs.Validation.TreasureSourceRules
{
    public static class TreasureSourceRulesValidation
    {
        static int checks;
        static void Check(bool value,string message){checks++;if(!value)throw new InvalidOperationException(message);}
        sealed class State:IItemSourceTables,IItemSourcePlayer,IItemSourceGachaTable
        {
            public readonly List<string> Calls=new List<string>();
            public readonly List<string> Errors=new List<string>();
            public OfflineItemSourceCatalog Catalog;
            public ArenaSeasonLimitedTreasureInfoParser Arena { get; set; }
            public bool FurnitureExists=true,Owned,RegionActive,ArenaLimited;
            public int Season;
            public int OpenAt=-1;
            public int ChestGachaItemId=>4010;
            public IItemSourceGachaTable Gachas=>this;
            public ItemSourceFurnitureInfo GetFurniture(int id){Calls.Add("furniture:"+id);return FurnitureExists?new ItemSourceFurnitureInfo{ClassId=id}:null;}
            public ItemSourceRegionInfo GetRegionByDropItemId(int id){Calls.Add("region-info:"+id);var row=Catalog.GetDropRegion(id);return row==null?null:new ItemSourceRegionInfo{ClassId=row.MapClassId,Region=row.Region};}
            public bool HasItem(int id,long count){Calls.Add("has:"+id+":"+count);return Owned;}
            public bool RegionIsActived(int map,int region){Calls.Add("active:"+map+":"+region);return RegionActive;}
            public bool IsArenaFunctionLimited { get { Calls.Add("arena-limit");return ArenaLimited; } }
            public int ArenaAwardSeasonId { get { Calls.Add("season");return Season; } }
            public IEnumerable<int> GetGachaIdsByTreasureId(int id){Calls.Add("gachas:"+id);return new[]{12,22,32};}
            public bool IsConditionMet(int id,IItemSourcePlayer player){Calls.Add("condition:"+id);return id==OpenAt;}
            public void ReportError(string method)=>Errors.Add(method);
            public O.Player OriginalPlayer(){return new O.Player {
                ReadItem=HasItem,ReadRegion=RegionIsActived,ReadArenaLimit=()=>IsArenaFunctionLimited,ArenaAwardSeasonId=Season };
            }
        }
        public static void Run()
        {
            try {
                string work=Environment.GetEnvironmentVariable("ZJCS_TREASURE_SOURCE_RULES_OUTPUT");
                if(string.IsNullOrEmpty(work)||!File.Exists(Path.Combine(work,".zjcs-validation.json")))throw new InvalidOperationException("Use an owned isolated workspace.");
                var raw=JObject.Parse(File.ReadAllText(Path.Combine(work,"treasure-source-raw-tables.json")));
                var tables=(JObject)raw["tables"];
                var rows=tables["arena_season_limited_treasure"].ToObject<ArenaSeasonLimitedTreasureInfo[]>();
                var pairs=tables["treasure"].ToObject<ItemSourceTreasureInfo[]>();
                var originalRows=tables["arena_season_limited_treasure"].ToObject<O.ArenaSeasonLimitedTreasureInfo[]>();
                var originalPairs=tables["treasure"].ToObject<O.TreasureInfo[]>();
                var state=new State {Catalog=OfflineItemSourceCatalog.LoadTreasures()};
                state.Arena=new ArenaSeasonLimitedTreasureInfoParser(rows,pairs,state.ReportError);
                var referenceArena=new O.ArenaSeasonLimitedTreasureInfoParser(originalRows,originalPairs);
                foreach(int season in new[]{int.MinValue,-1,0,1,2,3,4,5,6,7,8,100,int.MaxValue}){
                    state.Errors.Clear();O.Diagnostics.Errors.Clear();
                    Check(state.Arena.GetSeasonInterval(season)==referenceArena.GetSeasonInterval(season)
                        && state.Errors.SequenceEqual(O.Diagnostics.Errors),"original arena season interval and diagnostic branch");
                    foreach(var slot in (ArenaSeasonAwardSlot[])Enum.GetValues(typeof(ArenaSeasonAwardSlot)))
                        Check(state.Arena.GetSlotItemId(season,slot)==referenceArena.GetSlotItemId(season,slot),"original award slot, including absent/zero items");
                    foreach(int id in state.Catalog.ItemIds){
                        Check(state.Arena.IsArenaSeasonBound(id)==referenceArena.IsArenaSeasonBound(id)
                            && state.Arena.IsSeasonIntervalBound(id,season)==referenceArena.IsSeasonIntervalBound(id,season),"original treasure/piece season cache "+id);
                        bool a=state.Arena.TryGetDisplaySeasonInterval(id,season,out int x),b=referenceArena.TryGetDisplaySeasonInterval(id,season,out int y);
                        Check(a==b&&x==y,"original future/current/past season label selection "+id);
                    }
                }
                var rules=new ItemSourceRules(state);
                var original=new Dictionary<ItemSourceType,O.ItemSourceHandler>{
                    [ItemSourceType.PreciousChestGacha]=new O.ItemSourcePreciousChestGachaHandler(),
                    [ItemSourceType.ElementChestGacha]=new O.ItemSourceElementChestGachaHandler(),
                    [ItemSourceType.WorldExploreTreasure]=new O.ItemSourceWorldExploreTreasureHandler(),
                    [ItemSourceType.ArenaSeasonLimitedTreasure]=new O.ItemSourceArenaSeasonLimitedTreasureHandler(),
                    [ItemSourceType.Navigate]=new O.ItemSourceNavigateHandler()};
                O.Parsers.GameSettings.ChestGachaItemId=state.ChestGachaItemId;
                O.Parsers.Instance=new O.Parsers {
                    FurnitureInfoParser=new O.FurnitureInfoParser {Read=id=>{var row=state.GetFurniture(id);return row==null?null:new O.FurnitureInfo{ClassId=row.ClassId};}},
                    MapRegionInfoParser=new O.MapRegionInfoParser {Read=id=>{var row=state.GetRegionByDropItemId(id);return row==null?null:new O.MapRegionInfo{ClassId=row.ClassId,Region=row.Region};}},
                    TreasureGachaInfoParser=new O.TreasureGachaInfoParser {
                        ReadIds=id=>state.GetGachaIdsByTreasureId(id).ToList(),
                        Read=id=>new O.GachaInfo {Condition=new O.ICondition {Evaluate=player=>state.IsConditionMet(id,state)}} },
                    ArenaSeasonLimitedTreasureInfoParser=referenceArena };
                foreach(int variant in Enumerable.Range(0,5)){
                    state.FurnitureExists=variant!=0;state.Owned=variant>=2;state.RegionActive=variant==4;
                    state.ArenaLimited=variant<3;state.Season=variant==4?7:0;state.OpenAt=variant==4?22:-1;
                    foreach(int id in state.Catalog.ItemIds)foreach(var source in state.Catalog.GetSources(id)){
                        var player=state.OriginalPlayer();state.Calls.Clear();state.Errors.Clear();O.Diagnostics.Errors.Clear();
                        bool limited=rules.IsSourceLimited(new ItemSourceData(id,source.Type),state,out var reason);
                        // Original ArenaAwardSeasonId is a field; ignore the adapter getter marker when comparing calls.
                        var calls=state.Calls.Where(value=>value!="season").ToArray();var errors=state.Errors.ToArray();state.Calls.Clear();
                        bool expected=original[source.Type].IsSourceLimited(new O.ItemSourceData(id,source.Type),player,out var originalReason);
                        Check(limited==expected && reason.LimitCode==originalReason.LimitCode && calls.SequenceEqual(state.Calls)
                            && errors.SequenceEqual(O.Diagnostics.Errors),"original source gate, limit code and short-circuit call order "+source.Type+":"+id+":"+variant);
                    }
                }
                var unknown=new ItemSourceData(int.MaxValue,ItemSourceType.ArenaSeasonLimitedTreasure);
                state.Errors.Clear();Check(rules.IsSourceLimited(unknown,state,out var missing)&&missing.LimitCode==ItemSourceLimitCode.SourceNotExist
                    && state.Errors.SequenceEqual(new[]{"IsSourceLimited"}),"invalid arena binding retains the original explicit error");
                bool hidden=false;var condition=new DelegateCondition(()=>hidden);var blocked=new ItemSourceBlockData(1,ItemSourceType.Navigate,condition);
                Check(!blocked.IsHide(state),"unmet original block condition remains visible");hidden=true;Check(blocked.IsHide(state),"met block condition hides the source");
                int? local=null;int mapped=7;int mappedReads=0;
                var seasonOwner=new OfflineArenaRewardSeason(()=>local,()=>{mappedReads++;return mapped;});
                Check(seasonOwner.Current==7&&mappedReads==1,"unimplemented local season uses personal season mapping");
                local=5;Check(seasonOwner.Current==5&&mappedReads==1,"implemented local season takes priority without consulting personal rank");
                local=0;Check(seasonOwner.Current==0&&mappedReads==1,"an implemented zero local season is not replaced by a later personal season");
                local=null;mapped=-1;Check(seasonOwner.Current==0,"missing personal mapping remains an unstarted arena reward season");
                Debug.Log("TREASURE_SOURCE_RULES_RUNTIME_PASSED: "+checks);
                File.WriteAllText(Path.Combine(work,"treasure-source-rule-result.json"),JsonConvert.SerializeObject(new{success=true,checks}));
                EditorApplication.Exit(0);
            }catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
        }
        sealed class DelegateCondition:IItemSourceCondition {
            readonly Func<bool> read;public DelegateCondition(Func<bool> read){this.read=read;}public bool IsMet(IItemSourcePlayer player)=>read();
        }
    }
}
