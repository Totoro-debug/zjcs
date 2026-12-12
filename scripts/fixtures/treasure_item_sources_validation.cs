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
using O=TreasureItemSourceOriginal;

namespace Zjcs.Validation.TreasureItemSources
{
    public static class TreasureItemSourcesValidation
    {
        static int checks;
        static void Check(bool value,string message){checks++;if(!value)throw new InvalidOperationException(message);}
        public static void Run()
        {
            try {
                string work=Environment.GetEnvironmentVariable("ZJCS_TREASURE_ITEM_SOURCES_OUTPUT");
                if(string.IsNullOrEmpty(work)||!File.Exists(Path.Combine(work,".zjcs-validation.json")))throw new InvalidOperationException("Use an owned isolated workspace.");
                var raw=JObject.Parse(File.ReadAllText(Path.Combine(work,"treasure-source-raw-tables.json")));
                Check(!string.IsNullOrEmpty(raw.Value<string>("manifest")),"current original input");
                Check(Enum.GetNames(typeof(ItemSourceType)).SequenceEqual(Enum.GetNames(typeof(Zjcs.Official.ProfessionUI.ItemSourceType)))
                    && Enum.GetValues(typeof(ItemSourceType)).Cast<object>().Select(Convert.ToInt32).SequenceEqual(
                        Enum.GetValues(typeof(Zjcs.Official.ProfessionUI.ItemSourceType)).Cast<object>().Select(Convert.ToInt32)),
                    "the native UI includes every fixed-source kind with its original numeric identity");
                O.Parsers.Load((JObject)raw["tables"]);
                var catalog=OfflineItemSourceCatalog.LoadTreasures();
                Check(catalog.ItemIds.Count==3282,"every original treasure and fragment is represented, including records with no source");
                var config=new O.ItemSourceConfigAgent();var chest=new O.ItemSourceChestGachaAgent();
                var world=new O.ItemSourceWorldExploreTreasureAgent();var arena=new O.ItemSourceArenaSeasonLimitedTreasureAgent();
                var expected=new List<(O.ItemSourceData Source,string Parameter,int Element)>();
                // Other generators have independently proved disjoint output ranges for these selected IDs.
                foreach(var source in config.GenerateSourceData()){
                    Check(config.TryGetSourceParam(source,out string parameter),"original config parameter has its reference identity");
                    expected.Add((source,parameter,0));
                }
                foreach(var source in chest.GenerateSourceData()){
                    chest.TryGetElementType(source,out var element);expected.Add((source,string.Empty,(int)element));
                }
                foreach(var source in world.GenerateSourceData())expected.Add((source,string.Empty,0));
                foreach(var source in arena.GenerateSourceData())expected.Add((source,string.Empty,0));
                var selected=expected.Where(row=>catalog.ContainsItem(row.Source.ItemId)).ToArray();
                Check(selected.Length==4807,"complete original source multiplicity");
                foreach(int id in catalog.ItemIds){
                    var actual=catalog.GetSources(id);var original=selected.Where(row=>row.Source.ItemId==id).ToArray();
                    Check(actual.Count==original.Length,"original source count "+id);
                    for(int i=0;i<actual.Count;i++){
                        Check(actual[i].ItemId==id && actual[i].Type==original[i].Source.SourceType
                            && actual[i].Parameter==original[i].Parameter && actual[i].Element==original[i].Element
                            && actual[i].BlockCondition==0,"original source order, selector result and unchanged parameters "+id+":"+i);
                    }
                }
                var types=selected.Select(row=>row.Source.SourceType).Distinct().ToArray();
                Check(types.Contains(ItemSourceType.Navigate)&&types.Contains(ItemSourceType.PreciousChestGacha)
                    &&types.Contains(ItemSourceType.ElementChestGacha)&&types.Contains(ItemSourceType.WorldExploreTreasure)
                    &&types.Contains(ItemSourceType.ArenaSeasonLimitedTreasure),"all five original source kinds are exercised");
                foreach(var source in selected.Where(row=>row.Source.SourceType==ItemSourceType.WorldExploreTreasure)){
                    var original=O.Parsers.Instance.MapRegionInfoParser.GetInfoByDropItemId(source.Source.ItemId);
                    var actual=catalog.GetDropRegion(source.Source.ItemId);
                    Check(actual!=null && actual.MapClassId==original.ClassId && actual.Region==original.Region
                        && actual.NameKey=="region_"+original.ClassId+"_"+original.Region,
                        "actual original source region and localized name identity "+source.Source.ItemId);
                }
                Check(catalog.Texts.ContainsKey("ItemSourceType.PreciousChestGacha")
                    && catalog.Texts.ContainsKey("ui_item_source_arena_season_limited")
                    && catalog.Texts.ContainsKey("ui_item_source_activity_limit"),"source descriptions reuse the actual original language payload");
                bool rejected=false;try{catalog.GetSources(int.MaxValue);}catch(KeyNotFoundException){rejected=true;}
                Check(rejected,"unmigrated items cannot masquerade as source-free items");
                var doc=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-item-sources").text);
                var first=doc["Items"].First(row=>row["Sources"].HasValues);
                first["Sources"][0]["Type"]=9999;rejected=false;
                try{OfflineItemSourceCatalog.Parse(doc.ToString());}catch(FormatException){rejected=true;}
                Check(rejected,"unknown original source kinds fail explicitly");
                first["Sources"][0]["Type"]=(int)ItemSourceType.PreciousChestGacha;
                first["Sources"][0]["ItemId"]=-1;rejected=false;
                try{OfflineItemSourceCatalog.Parse(doc.ToString());}catch(FormatException){rejected=true;}
                Check(rejected,"a source cannot bind to a different parent item");
                var entry=catalog.GetSources(catalog.ItemIds.First(id=>catalog.GetSources(id).Count>0));
                rejected=false;try{((IList<OfflineItemSourceCatalog.Entry>)entry).Clear();}catch(NotSupportedException){rejected=true;}
                Check(rejected,"scene adapters cannot mutate the shared original source catalog");
                Debug.Log("TREASURE_ITEM_SOURCES_RUNTIME_PASSED: "+checks);
                File.WriteAllText(Path.Combine(work,"treasure-item-source-result.json"),JsonConvert.SerializeObject(new{success=true,checks,items=catalog.ItemIds.Count,sources=selected.Length}));
                EditorApplication.Exit(0);
            }catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
        }
    }
}
