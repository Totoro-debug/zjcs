using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using A=Zjcs.Official.AchievementRules;
using O=AchievementSegmentsOracle;

public static class AchievementRewardsValidation
{
    static int checks;
    static string Work=>Environment.GetEnvironmentVariable("ZJCS_ACHIEVEMENT_REWARDS_OUTPUT");
    static void Check(bool value,string label){checks++;if(!value)throw new Exception("Achievement rewards: "+label);}
    static string Json(object value)=>JsonConvert.SerializeObject(value);
    sealed class Key:A.AchievementDataKey
    {
        readonly A.AchievementType type;readonly string param;
        public Key(A.AchievementType type,string param){this.type=type;this.param=param;}
        public override A.AchievementType AchievementType=>type;
        public override bool Equals(object other)=>other is Key key&&type==key.type&&param==key.param;
        public override int GetHashCode()=>unchecked((int)type*397+(param?.GetHashCode()??0));
    }
    sealed class OriginalKey:O.AchievementDataKey
    {
        readonly O.AchievementType type;readonly string param;
        public OriginalKey(O.AchievementType type,string param){this.type=type;this.param=param;}
        public override O.AchievementType AchievementType=>type;
        public override bool Equals(object other)=>other is OriginalKey key&&type==key.type&&param==key.param;
        public override int GetHashCode()=>unchecked((int)type*397+(param?.GetHashCode()??0));
    }
    static JArray Rows()
    {
        var rows=new JArray();
        foreach(int group in new[]{42,14,32})for(int i=0;i<8;i++)rows.Add(new JObject{
            ["Id"]=group*1000+i+1,["Group"]=group,["AchievementType"]=group==32?71:15,
            ["GroupParams"]=group.ToString(),["CompleteParams"]="{Count:"+(i+1)+"}",
            ["CycleIncrementParams"]=null,["CycleCount"]=0,["Reward"]=new JObject{["41400"]=i+1}});
        return rows;
    }
    static A.AchievementRawInfoParser LocalParser(JArray rows)=>new A.AchievementRawInfoParser(rows.ToObject<A.AchievementRawInfo[]>(),
        (type,json)=>type==(A.AchievementType)15?(A.IAchievementData)JsonConvert.DeserializeObject<A.AchievementDataTreasureStarCount>(json):
        JsonConvert.DeserializeObject<A.AchievementDataTreasureTimeSandCostItem>(json),(type,param)=>new Key(type,param));
    static O.AchievementRawInfoParser OriginalParser(JArray rows)=>new O.AchievementRawInfoParser(rows.ToObject<O.AchievementRawInfo[]>(),
        (type,json)=>type==(O.AchievementType)15?(O.IAchievementData)JsonConvert.DeserializeObject<O.AchievementDataTreasureStarCount>(json):
        JsonConvert.DeserializeObject<O.AchievementDataTreasureTimeSandCostItem>(json),(type,param)=>new OriginalKey(type,param));
    static object State(A.AchievementRewardPlayer p)=>p.AchievementManager.Select(type=>new{Type=(int)type.Key,
        Groups=type.Value.GroupRecords.Select(group=>new{group.Key,group.Value.CanRewardsMaxIndex,group.Value.GotRewardMaxIndex})});
    static object State(O.AchievementRewardPlayer p)=>p.AchievementManager.Select(type=>new{Type=(int)type.Key,
        Groups=type.Value.GroupRecords.Select(group=>new{group.Key,group.Value.CanRewardsMaxIndex,group.Value.GotRewardMaxIndex})});
    static List<string> Events(A.AchievementRewardPlayer p,A.AchievementRawInfoParser parser)
    {var list=new List<string>();p.OnUpdateAchievementData+=key=>list.Add("update:"+parser.GetAchievementKeyToGroup(key));
        p.OnRecordAlreadyGotAchievementReward+=i=>list.Add("index:"+i);p.OnRecordAlreadyGotAchievementRewardByGroupId+=g=>list.Add("group:"+g);
        p.OnRecordAlreadyGotAchievementRewardBatch+=()=>list.Add("batch");return list;}
    static List<string> Events(O.AchievementRewardPlayer p,O.AchievementRawInfoParser parser)
    {var list=new List<string>();p.OnUpdateAchievementData+=key=>list.Add("update:"+parser.GetAchievementKeyToGroup(key));
        p.OnRecordAlreadyGotAchievementReward+=i=>list.Add("index:"+i);p.OnRecordAlreadyGotAchievementRewardByGroupId+=g=>list.Add("group:"+g);
        p.OnRecordAlreadyGotAchievementRewardBatch+=()=>list.Add("batch");return list;}
    static void Records()
    {
        foreach(int can in new[]{-2,-1,0,2,7})foreach(int got in new[]{-1,0,2,7})foreach(int target in new[]{-2,-1,0,1,2,3,7,8})
        {
            var a=new A.PlayerAchievementRecordDataWrap(new A.AchievementRecordData{CanRewardsMaxIndex=can,GotRewardMaxIndex=got});
            var o=new O.PlayerAchievementRecordDataWrap(new O.AchievementRecordData{CanRewardsMaxIndex=can,GotRewardMaxIndex=got});
            Check(a.IsCanGetReward(target)==o.IsCanGetReward(target)&&a.IsAlreadyGotReward(target)==o.IsAlreadyGotReward(target)&&
                a.IsAnyCanGetReward()==o.IsAnyCanGetReward(),"original ready, received and decreasing-progress queries");
            Check(a.TryAddGotRewardByIndex(7,target)==o.TryAddGotRewardByIndex(7,target)&&a.GotRewardMaxIndex==o.GotRewardMaxIndex,
                "original contiguous-prefix enforcement");
            Check(a.TrySetCanRewardsMaxIndex(target)==o.TrySetCanRewardsMaxIndex(target)&&a.CanRewardsMaxIndex==o.CanRewardsMaxIndex,
                "original equal/decreasing/negative maximum assignment");
        }
    }
    public static void Run()
    {
        try
        {
            Records();var rows=Rows();var parser=LocalParser(rows);var reference=OriginalParser(rows);
            foreach(int group in new[]{14,32})foreach(int maximum in new[]{-1,0,1,4,7})foreach(int got in new[]{-1,0,1,4,7})
                foreach(int count in new[]{-2,-1,0,1,2,5,100})foreach(bool notify in new[]{false,true})
            {
                var a=new A.AchievementRewardPlayer(7,parser,Array.Empty<A.AchievementType>());
                var o=new O.AchievementRewardPlayer(7,reference,Array.Empty<O.AchievementType>());
                var events=Events(a,parser);var oldEvents=Events(o,reference);
                var key=parser.GetAchievementGroupToKey(group);var oldKey=reference.GetAchievementGroupToKey(group);
                a.RecordAchievementRewardByMaxIndex(key,maximum);o.RecordAchievementRewardByMaxIndex(oldKey,maximum);
                if(maximum>=0){a.AchievementManager[key.AchievementType].GetGroupRecord(group).GotRewardMaxIndex=got;
                    o.AchievementManager[oldKey.AchievementType].GetGroupRecord(group).GotRewardMaxIndex=got;}
                Check(a.TryGetCanGetAchievementRewardMaxIndex(group,out int max)==o.TryGetCanGetAchievementRewardMaxIndex(group,out int oldMax)&&max==oldMax,
                    "original available maximum and missing type");
                int result=a.TryRecordAlreadyGotAchievementReward(group,count,out var ids,out var rewards,notify);
                int oldResult=o.TryRecordAlreadyGotAchievementReward(group,count,out var oldIds,out var oldRewards,notify);
                Check(result==oldResult&&ids.SetEquals(oldIds)&&Json(rewards)==Json(oldRewards),"original errors, count clamp, reward copies and identity prefix");
                Check(Json(State(a))==Json(State(o))&&Json(events)==Json(oldEvents),"original mutation and exact notification order");
                Check(a.TryResetAchievementGroupRecord(key)==o.TryResetAchievementGroupRecord(oldKey)&&Json(State(a))==Json(State(o)),"original explicit reset");
            }
            foreach(bool configured in new[]{false,true})foreach(bool same in new[]{false,true})foreach(int count in new[]{-1,0,1,3,100})
            {
                var a=new A.AchievementRewardPlayer(7,parser,configured?new[]{(A.AchievementType)15}:Array.Empty<A.AchievementType>());
                var o=new O.AchievementRewardPlayer(7,reference,configured?new[]{(O.AchievementType)15}:Array.Empty<O.AchievementType>());
                var events=Events(a,parser);var oldEvents=Events(o,reference);
                foreach(int g in new[]{42,14,32}){a.RecordAchievementRewardByMaxIndex(parser.GetAchievementGroupToKey(g),g==42?0:3);
                    o.RecordAchievementRewardByMaxIndex(reference.GetAchievementGroupToKey(g),g==42?0:3);}
                a.ApplySuccessfulClaimResponse(14,count,same);o.ApplySuccessfulClaimResponse(14,count,same);
                Check(Json(State(a))==Json(State(o))&&Json(events)==Json(oldEvents),"successful same-type callback dictionary order and per-group count");
                if((configured||same)&&count==3)Check(a.AchievementManager[(A.AchievementType)15].GetGroupRecord(42).GotRewardMaxIndex==0&&
                    a.AchievementManager[(A.AchievementType)15].GetGroupRecord(14).GotRewardMaxIndex==2,"original callback passes initial count to each group");
                a.FireOnRecordAlreadyGotAchievementRewardBatch();o.FireOnRecordAlreadyGotAchievementRewardBatch();
                Check(Json(events)==Json(oldEvents),"original final batch event");
            }
            File.WriteAllText(Path.Combine(Work,"result.json"),Json(new{success=true,checks}));
            Debug.Log("ACHIEVEMENT_REWARDS_PASSED: "+checks+" checks");EditorApplication.Exit(0);
        }
        catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
    }
}
