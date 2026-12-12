using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using O=WorkbenchItemOriginal;

namespace Zjcs.Validation.WorkbenchItems {
public static class WorkbenchItemDetailsValidation {
    static int checks;
    static void Check(bool value,string message){checks++;if(!value)throw new InvalidOperationException(message);}
    static List<(O.ItemSourceData Source,string Parameter)> OriginalRows(JObject tables,HashSet<int> wanted){
        O.Parsers.Load(tables);
        var config=new O.ItemSourceConfigAgent();
        var expected=new List<(O.ItemSourceData Source,string Parameter)>();
        foreach(var row in new O.ItemSourceQuickBuyAgent().GenerateSourceData())expected.Add((row,string.Empty));
        foreach(var row in config.GenerateSourceData()){
            Check(config.TryGetSourceParam(row,out var parameter),"Original config parameter identity is preserved.");
            expected.Add((row,parameter));
        }
        foreach(var row in new O.ItemSourceItemMergeAgent().GenerateSourceData())expected.Add((row,string.Empty));
        var ignored=new HashSet<int>(tables["game_settings"]["IgnoreSourceItemIdList"].Values<int>());
        expected.RemoveAll(row=>ignored.Contains(row.Source.ItemId));
        foreach(var row in new O.ItemSourceMapResourceAgent().GenerateSourceData())expected.Add((row,string.Empty));
        expected=expected.Where(row=>wanted.Contains(row.Source.ItemId)).ToList();
        return expected;
    }
    static void CompareRows(JToken records,List<(O.ItemSourceData Source,string Parameter)> expected){
        foreach(var record in records){
            int id=(int)record["ItemId"];
            var actual=record["Rows"].ToArray();var original=expected.Where(row=>row.Source.ItemId==id).ToArray();
            Check(actual.Length==original.Length,"Original source multiplicity for "+id);
            for(int index=0;index<actual.Length;index++){
                var row=original[index];
                Check((int)actual[index]["Type"]==(int)row.Source.SourceType&&
                (string)actual[index]["Parameter"]==row.Parameter&&
                (int)actual[index]["BlockCondition"]==(row.Source is O.ItemSourceBlockData block?block.BlockCondition.Id:0),
                "Original source order, parameter and condition identity for "+id+":"+index);
            }
        }
    }
    public static void Run(){
        try {
            var work=Environment.GetEnvironmentVariable("ZJCS_WORKBENCH_ITEM_DATA_OUTPUT");
            if(string.IsNullOrEmpty(work)||!File.Exists(Path.Combine(work,".zjcs-validation.json")))throw new InvalidOperationException("Use the owned source project and reference workspace.");
            var data=JObject.Parse(Resources.Load<TextAsset>("Treasure/workbench-item-details").text);
            var raw=JObject.Parse(File.ReadAllText(Path.Combine(work,"workbench-source-reference-tables.json")));
            var tables=(JObject)raw["tables"];
            Check(!string.IsNullOrEmpty((string)data["manifest"]),"All new definitions use the selected current original source.");
            O.Parsers.Load(tables);
            var wanted=new HashSet<int>(data["Items"].Select(row=>(int)row["ClassId"]));
            Check(wanted.Count==18,"All consumed workbench material and gift reward definitions are imported.");
            var expected=OriginalRows(tables,wanted);
            CompareRows(data["VerifiedSources"],expected);
            Check(expected.Count==17,"Every original source row is retained.");
            var sourceItems=tables["item"].ToDictionary(row=>(int)row["ClassId"]);
            var texts=data["Texts"].ToDictionary(row=>(string)row["Key"],row=>(string)row["Value"]);
            foreach(var item in data["Items"]){
                int id=(int)item["ClassId"];var original=sourceItems[id];
                Check(O.ItemDetailDialogFactory.GetItemDetailDialogType(original.ToObject<O.ItemInfo>())==typeof(O.ItemDetailDialog),
                    "The unchanged original factory selects its ordinary native dialog for "+id);
                foreach(var field in new[]{"RawIcon","IconEffect","Quality","ItemType","CanOverlap","ShowPlayerItemCount","ShowUseDetail"})
                    Check(JToken.DeepEquals(item[field],original[field]),"The original item field is preserved: "+id+":"+field);
                Check(texts.ContainsKey((string)item["NameKey"]),"The actual original item name is available: "+id);
            }
            var empty=data["VerifiedSources"].Where(row=>!row["Rows"].HasValues).Select(row=>(int)row["ItemId"]);
            Check(empty.SequenceEqual(data["VerifiedSourceFreeItems"].Values<int>()),"Empty sources are emitted only after all other agents are proven disjoint.");
            Check(!data["CountLimits"].HasValues&&!data["Items"].Any(row=>(bool)row["HasOutputAdditionGroup"]),
                "No consumed current item requires a count-limit or output-addition detail branch.");
            var probes=JArray.Parse(File.ReadAllText(Path.Combine(work,"workbench-item-source-probes.json")));
            foreach(var probe in probes){
                var original=OriginalRows((JObject)probe["Tables"],wanted);
                CompareRows(probe["Expected"],original);
                if((string)probe["Name"]=="ignore_before_map")
                    Check(original.Where(row=>row.Source.ItemId==1).All(row=>row.Source.SourceType==O.ItemSourceType.MapResource),"Ignore removal precedes the later map agent.");
                else Check(original.Count(row=>row.Source.ItemId==1&&row.Source.SourceType==O.ItemSourceType.DelegateTask)==2,
                    "Repeated config sources retain distinct identities and their original conditions.");
            }
            File.WriteAllText(Path.Combine(work,"workbench-item-data-result.json"),new JObject{["success"]=true,["checks"]=checks,["items"]=wanted.Count,["sources"]=expected.Count}.ToString());
            Debug.Log("WORKBENCH_ITEM_DATA_RUNTIME_PASSED: "+checks);EditorApplication.Exit(0);
        } catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
    }
}
}
