using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Official.TreasureTaskRules;
using O = TreasureTaskOriginal;

namespace Zjcs.Validation.TreasureTasks
{
    public static class TreasureTasksValidation
    {
        static int checks;
        static void Check(bool value,string message) { checks++; if(!value)throw new InvalidOperationException(message); }
        sealed class Player : ITreasureTaskPlayer
        {
            public readonly O.Player Original = new O.Player();
            public T GetBlackboardDataValue<T>(BlackboardDataKey key) => Original.GetBlackboardDataValue<T>(key);
        }
        public static void Run()
        {
            try {
                string work=Environment.GetEnvironmentVariable("ZJCS_TREASURE_TASKS_OUTPUT");
                if(string.IsNullOrEmpty(work)||!File.Exists(Path.Combine(work,".zjcs-validation.json")))throw new InvalidOperationException("Use an owned isolated workspace.");
                var data=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-task-data").text);
                var catalog=OfflineTreasureTaskCatalog.LoadDefault();
                Check(catalog.ClassIds.Count==1641 && catalog.TaskClassIds.Count==75,"complete fixed-source configuration");
                var forest=new O.WorldStageTypeForestInfoParser();
                foreach(var row in data["Forest"]) {
                    var parent=(MapEntityWorldStageType)row.Value<int>("ParentType");
                    if(parent==MapEntityWorldStageType.None)continue;
                    if(!forest.Children.TryGetValue(parent,out var children))forest.Children.Add(parent,children=new HashSet<MapEntityWorldStageType>());
                    children.Add((MapEntityWorldStageType)row.Value<int>("WorldStageType"));
                }
                O.Parsers.Instance.WorldStageTypeForestInfoParser=forest;
                var player=new Player(); var kinds=new HashSet<string>();
                foreach(var row in data["Treasures"]) {
                    int id=row.Value<int>("ClassId"); var config=row["Data"];
                    if(config.Type==JTokenType.Null){Check(catalog.GetCurrentCount(id,player)==null,"non-task preview remains null");continue;}
                    string kind=config.Value<string>("_type");kinds.Add(kind);
                    var type=typeof(O.TreasureDataBase).Assembly.GetType("TreasureTaskOriginal."+kind,true);
                    var original=(O.TreasureDataBase)Activator.CreateInstance(type);
                    JsonConvert.PopulateObject(config.ToString(),original);
                    Check(catalog.GetCurrentCount(id,player)==original.GetCurrentCount(player.Original),"original absent-key default "+id);
                    var keys=original.GetBlackboardDataKeys();
                    foreach(var key in keys) {
                        if(!player.Original.BlackboardDataManager.TryGetValue(key.BlackboardDataType,out var values))
                            player.Original.BlackboardDataManager.Add(key.BlackboardDataType,values=new O.BlackboardDataWrap());
                        values.Values[key.ParamsKey]=id*100000L+key.ParamsKey.Length;
                    }
                    Check(catalog.GetCurrentCount(id,player)==original.GetCurrentCount(player.Original),"unchanged original key order and long sum "+id);
                    Check(catalog.GetCurrentCount(id,player)==catalog.GetCurrentCount(id,player),"cached query is repeatable "+id);
                    foreach(var key in keys) player.Original.BlackboardDataManager[key.BlackboardDataType].Values[key.ParamsKey]=long.MaxValue;
                    Check(catalog.GetCurrentCount(id,player)==original.GetCurrentCount(player.Original),"original unchecked long overflow "+id);
                    player.Original.BlackboardDataManager.Clear();
                }
                Check(kinds.Count==10,"all original query variants are exercised");
                Check(new BlackboardDataKeyCostItem(115,null).ParamsKey=="115_ALL"
                    && new BlackboardDataKeyGetItem(115,SourceOperate.FruitTree).ParamsKey=="FruitTree"
                    && new BlackboardDataKeyGetItem(57,SourceOperate.FruitTree).ParamsKey=="FruitTree",
                    "original cost and get keys retain their distinct identity rules");
                Check(new BlackboardDataKeyGameEndResult(-1,true).ParamsKey=="-1_True"
                    && new BlackboardDataKeyTaskCompleteTimes(TaskType.Daily).ParamsKey=="Daily","original boolean and enum identities");
                var source=(JObject)data.DeepClone();
                source["Treasures"]=new JArray(new JObject { ["ClassId"]=1,["Data"]=new JObject { ["_type"]="TreasureDataGetItem",["ItemClassId"]=115,["SourceOperates"]=new JArray() }});
                Check(OfflineTreasureTaskCatalog.Parse(source.ToString()).GetCurrentCount(1,player)==0,"empty source set queries no keys");
                source["Treasures"][0]["Data"]["SourceOperates"]=JValue.CreateNull();
                player.Original.BlackboardDataManager.Add(BlackboardDataType.GetItem,new O.BlackboardDataWrap());
                player.Original.BlackboardDataManager[BlackboardDataType.GetItem].Values["ALL"]=47;
                Check(OfflineTreasureTaskCatalog.Parse(source.ToString()).GetCurrentCount(1,player)==47,"null source set queries ALL");
                source["Forest"]=new JArray(
                    new JObject { ["WorldStageType"]=201,["ParentType"]=0 },
                    new JObject { ["WorldStageType"]=601,["ParentType"]=201 },
                    new JObject { ["WorldStageType"]=602,["ParentType"]=601 });
                source["Treasures"][0]["Data"]=new JObject { ["_type"]="TreasureDataMapExploreData",["MapClassId"]=-1,
                    ["SpawnOrEnd"]=false,["MapEntityWorldStageTypes"]=new JArray(201) };
                var explore=new O.BlackboardDataWrap();
                player.Original.BlackboardDataManager.Add(BlackboardDataType.MapExploreData,explore);
                explore.Values[new BlackboardDataKeyMapExploreData(-1,-1,-1,(MapEntityWorldStageType)201,false).ParamsKey]=3;
                explore.Values[new BlackboardDataKeyMapExploreData(-1,-1,-1,(MapEntityWorldStageType)601,false).ParamsKey]=7;
                explore.Values[new BlackboardDataKeyMapExploreData(-1,-1,-1,(MapEntityWorldStageType)602,false).ParamsKey]=1000;
                Check(OfflineTreasureTaskCatalog.Parse(source.ToString()).GetCurrentCount(1,player)==10,
                    "forest adds immediate children and excludes grandchildren");
                bool rejected=false;try{catalog.GetCurrentCount(-1,player);}catch(KeyNotFoundException){rejected=true;}
                Check(rejected,"unknown treasure cannot silently become a zero task");
                source["Treasures"][0]["Data"]["_type"]="InventedTask";rejected=false;
                try{OfflineTreasureTaskCatalog.Parse(source.ToString());}catch(FormatException){rejected=true;}
                Check(rejected,"unknown original variants fail explicitly");
                Debug.Log("TREASURE_TASKS_RUNTIME_PASSED: "+checks);
                File.WriteAllText(Path.Combine(work,"task-query-result.json"),JsonConvert.SerializeObject(new {success=true,checks}));
                EditorApplication.Exit(0);
            }catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
        }
    }
}
