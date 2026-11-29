using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using A=Zjcs.Official.AchievementRules;
using O=AchievementSegmentsOracle;

public static class AchievementSegmentsValidation
{
    static string Work=>Environment.GetEnvironmentVariable("ZJCS_ACHIEVEMENT_SEGMENTS_OUTPUT");
    static int checks,entries;
    static void Check(bool value,string label){checks++;if(!value)throw new Exception("Achievement segments: "+label);}
    static string Json(object value)=>JsonConvert.SerializeObject(value);
    static long Count(object data)=>(long)data.GetType().GetField("Count").GetValue(data);
    static A.IAchievementData Data(A.AchievementType type,string json)=>(A.IAchievementData)JsonConvert.DeserializeObject(json,
        typeof(A.IAchievementData).Assembly.GetType("Zjcs.Official.AchievementRules.AchievementData"+type,true));
    static O.IAchievementData OriginalData(O.AchievementType type,string json)=>(O.IAchievementData)JsonConvert.DeserializeObject(json,
        typeof(O.IAchievementData).Assembly.GetType("AchievementSegmentsOracle.AchievementData"+type,true));
    static A.AchievementRawInfoParser Local(JArray rows,List<string> errors)=>new A.AchievementRawInfoParser(
        rows.ToObject<A.AchievementRawInfo[]>(),Data,(type,param)=>new A.AchievementDataKeyNormal(type),errors.Add);
    static O.AchievementRawInfoParser Original(JArray rows,List<string> errors)=>new O.AchievementRawInfoParser(
        rows.ToObject<O.AchievementRawInfo[]>(),OriginalData,(type,param)=>new O.AchievementDataKeyNormal(type),errors.Add);
    static object Snapshot(A.AchievementInfo row)=>row.AchievementData==null?null:new{
        row.Id,row.Group,row.Index,row.RawId,Type=(int)row.AchievementType,Target=Count(row.AchievementData),row.Reward};
    static object Snapshot(O.AchievementInfo row)=>row.AchievementData==null?null:new{
        row.Id,row.Group,row.Index,row.RawId,Type=(int)row.AchievementType,Target=Count(row.AchievementData),row.Reward};
    static void Compare(JArray rows)
    {
        var errors=new List<string>();var originalErrors=new List<string>();
        var index=Local(rows,errors);var reference=Original(rows,originalErrors);
        Check(Json(index.GroupToInfosCountDict)==Json(reference.GroupToInfosCountDict),"original segment boundaries and group order");
        Check(errors.Count==originalErrors.Count,"original invalid-row error branches");
        foreach(var group in reference.GetAllAchievementDataGroupIds())
        {
            var actual=index.GetAchievementInfoListByGroupId(group);var expected=reference.GetAchievementInfoListByGroupId(group);
            Check(actual.Count==expected.Count,"original lazy list count");
            var positions=actual.Count>10000?new[]{0,1,actual.Count/2,actual.Count-1}:Enumerable.Range(0,actual.Count).ToArray();
            foreach(int i in positions)
            {
                Check(Json(Snapshot(actual[i]))==Json(Snapshot(expected[i])),"original anchor, cyclic target, template reward and generated identity");
                Check(Json(Snapshot(index.GetAchievementInfoById(actual[i].Id)))==Json(Snapshot(actual[i])),"signed generated identity resolves the same entry");
                entries++;
            }
            Check(index.GetAchievementInfoByGroupAndIndex(group,-1).AchievementData==null&&
                index.GetAchievementInfoByGroupAndIndex(group,actual.Count).AchievementData==null,"original out-of-range empty entry");
        }
    }
    static JObject Row(int id,int group,long count,bool increment=false,int cycles=0,int type=15)=>new JObject{
        ["Id"]=id,["Group"]=group,["AchievementType"]=type,["GroupParams"]=null,
        ["CompleteParams"]=increment?null:"{Count:"+count+"}",
        ["CycleIncrementParams"]=increment?"{Count:"+count+"}":null,["CycleCount"]=cycles,
        ["Reward"]=new JObject{["41400"]=id}};
    static void Edges()
    {
        var mixed=new JArray(Row(105,14,7,true,1),Row(103,14,5,true),Row(101,14,10),Row(104,14,100),Row(102,14,3,true,2));
        Compare(mixed);
        var index=Local(mixed,new List<string>());
        var list=index.GetAchievementInfoListByGroupId(14);
        Check(list.Select(row=>Count(row.AchievementData)).SequenceEqual(new long[]{10,13,18,21,26,100,107}),
            "single rows after a cycle and the next cycle use their own original anchor");
        Check(list.Select(row=>row.RawId).SequenceEqual(new[]{101,102,103,102,103,104,105}),"cyclic reward templates alternate in original order");
        Compare(new JArray(Row(1,14,3,true,2)));
        Compare(new JArray(Row(1,14,10),Row(2,14,3,true)));
        Compare(new JArray(Row(1,14,10,false,1)));
        Compare(new JArray(Row(1,14,10),Row(2,14,3,true,1048574)));
        Compare(new JArray(Row(1,14,10),Row(2,14,3,true,1048575)));
        Compare(new JArray(Row(1,14,10),Row(2,14,3,true,2,71)));
        foreach(int group in new[]{0,14,32,4095,4096})foreach(int i in new[]{0,1,524287,524288,1048574})
        {
            int encoded=A.AchievementInfo.GroupAndIndexToId(group,i);
            Check(encoded==O.AchievementInfo.GroupAndIndexToId(group,i),"original signed 12/20-bit identifier");
            Check(A.AchievementInfo.GetGroupAndIndex(encoded)==(group&4095,i),"unsigned decoding preserves high indexes");
        }
        var first=Local(new JArray(Row(1,14,10)),new List<string>());
        var entry=first.GetAchievementInfoByGroupAndIndex(14,0);var retained=first.GetAchievementInfoListByGroupId(14);
        var second=Local(new JArray(Row(1,32,99,false,0,71)),new List<string>());
        Check(entry.Group==14&&(int)entry.AchievementType==15&&retained[0].Group==14&&second.GetAchievementInfoByGroupAndIndex(32,0).Group==32,
            "entries and lazy lists retain their own parser when another feature opens a catalog");
    }
    public static void Run()
    {
        try
        {
            var raw=JObject.Parse(File.ReadAllText(Path.Combine(Work,"OriginalAchievementSegments.json")));
            var rows=(JArray)raw["Rows"];Compare(rows);Edges();
            var original=Original(rows,new List<string>());var catalog=OfflineTreasureGiftCatalog.LoadDefault();
            foreach(int type in new[]{15,71})
            {
                original.TryGetGroupIdsByAchievementType((O.AchievementType)type,out var groups);
                Check(catalog.Groups(type).SequenceEqual(groups),"installed current gift group identity and order");
                foreach(int group in groups)
                {
                    var expected=original.GetAchievementInfoListByGroupId(group);
                    Check(catalog.Count(group)==expected.Count,"installed current gift count includes every cyclic segment");
                    long previous=long.MinValue;
                    for(int i=0;i<expected.Count;i++)
                    {
                        var value=catalog.Get(group,i);var source=expected[i];
                        Check(value.Id==source.Id&&value.TemplateId==source.RawId&&value.Type==(int)source.AchievementType&&
                            value.Target==Count(source.AchievementData)&&Json(value.Rewards)==Json(source.Reward),"installed current threshold and reward match source index");
                        Check(value.Target>=previous,"current selected gift thresholds support the original progress ordering");previous=value.Target;
                    }
                    Check(catalog.Get(group,-1)==null&&catalog.Get(group,expected.Count)==null,"gift owner rejects positions outside its source group");
                }
            }
            Check(catalog.Groups(-1).Count==0&&catalog.Count(-1)==0,"unbound gift types and groups remain empty");
            File.WriteAllText(Path.Combine(Work,"result.json"),Json(new{success=true,checks,entries,rawRows=rows.Count}));
            Debug.Log("ACHIEVEMENT_SEGMENTS_PASSED: "+checks+" checks / "+entries+" source entries");EditorApplication.Exit(0);
        }
        catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
    }
}
