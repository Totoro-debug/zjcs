using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using P=Zjcs.Official.ProfessionUI;
using PA=Zjcs.Official.ProfessionUI.TipDotDailyDungeonAchievementConditionNode;
using PU=Zjcs.Official.ProfessionUI.TipDotDailyDungeonCanUnlockDifficultyConditionNode;
using PF=Zjcs.Official.ProfessionUI.TipDotDailyDungeonFreeCountCondtionNode;

public static class CurrentDungeonTipNodesValidation
{
    static int comparisons;
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current original tip comparison: "+message);}
    static bool Bit(int value,int bit)=>(value&(1<<bit))!=0;
    public static void Check()
    {
        Require((int)Common.FunctionType.AchievementGroup==136,"current original achievement function identity");
        comparisons=0;Achievements();Unlocks();FreeCounts();EventsAndClones();
        Debug.Log("Current original dungeon tip-node comparisons passed: "+comparisons+" predicates, original event filters, subscriptions, retained count text and independent clones.");
    }
    static DailyDungeonInstanceInfo ReferenceInfo(int id,int? difficulty)=>new DailyDungeonInstanceInfo{DungeonBattleId=id,DailyDungeonDifficulty=difficulty.HasValue?(Common.DailyDungeonDifficulty?)difficulty.Value:null};
    static T Bind<T>(T node,Host host,Info info)where T:P.TipDotConditionNodeBase
    {node.NodeKey=new P.TipDotNodeKey("CurrentDungeonComparison","Node",info);node.NodeManager=host;node.Player=host;node.Rules=host;node.PresetData=new P.TipDotNodePresetData();node.IsActive=true;return node;}
    static void Same(bool reference,bool port,string message){comparisons++;Require(reference==port,message);}
    static void Predicate(TipDotConditionNodeBase reference,P.TipDotConditionNodeBase port,Host host,string message)
    {
        ReferenceTipInput.Calls.Clear();host.Calls.Clear();Same(reference.CheckShowTip(),port.CheckShowTip(),message);
        Require(ReferenceTipInput.Calls.SequenceEqual(host.Calls),"source query arguments/order: "+message);
    }
    static void Achievements()
    {
        for(int bits=0;bits<256;bits++)
        {
            ReferenceTipInput.Reset();ReferenceTipInput.HasInfo=Bit(bits,0);ReferenceTipInput.Limited=Bit(bits,1);ReferenceTipInput.Unlocked=Bit(bits,2);ReferenceTipInput.Visible=Bit(bits,3);
            ReferenceTipInput.Personal=Bit(bits,6);ReferenceTipInput.Top=Bit(bits,7);
            var host=new Host();var original=new TipDotDailyDungeonAchievementConditionNode{Instance=ReferenceInfo(11,0),CheckPersonalGrade=Bit(bits,4),CheckTopGrade=Bit(bits,5),AchievementTypeAndParamList=new List<Common.AchievementTypeAndParamItem>()};
            var port=Bind(new PA{DungeonServices=host,CheckPersonalGrade=original.CheckPersonalGrade,CheckTopGrade=original.CheckTopGrade,AchievementTypeAndParamList=new List<P.AchievementTypeAndParamItem>()},host,new Info(11,0));
            original.Init();port.Init();Predicate(original,port,host,"achievement gates "+bits);original.Release();port.Release();
            Require(host.MapCount==0,"achievement release map subscription");
        }
        foreach(int? difficulty in new int?[]{null,0,50})
        {
            ReferenceTipInput.Reset();ReferenceTipInput.Personal=true;var host=new Host();
            var original=new TipDotDailyDungeonAchievementConditionNode{Instance=ReferenceInfo(11,difficulty),CheckPersonalGrade=true,AchievementTypeAndParamList=new List<Common.AchievementTypeAndParamItem>()};
            var port=Bind(new PA{DungeonServices=host,CheckPersonalGrade=true,AchievementTypeAndParamList=new List<P.AchievementTypeAndParamItem>()},host,new Info(11,difficulty));
            original.Init();port.Init();Predicate(original,port,host,"nullable achievement difficulty");original.Release();port.Release();
        }
    }
    static void Unlocks()
    {
        foreach(int id in new[]{-1,0,11})foreach(int? difficulty in new int?[]{null,0,3,50})foreach(int mode in Enumerable.Range(0,4))foreach(int bits in Enumerable.Range(0,4))
        {
            ReferenceTipInput.Reset();ReferenceTipInput.HasInfo=Bit(bits,0);if(Bit(bits,1))ReferenceTipInput.Possible.AddRange(new[]{0,3,50});
            ReferenceTipInput.UnlockedByDungeon.Clear();if(mode!=0)ReferenceTipInput.UnlockedByDungeon[id]=new Common.PlayerUnlockedDifficultyDictSubValueWrap();
            if(mode==2)ReferenceTipInput.UnlockedByDungeon[id].Add(Common.DailyDungeonDifficulty.Normal);
            if(mode==3)ReferenceTipInput.UnlockedByDungeon[id].Add(Common.DailyDungeonDifficulty.Hell);
            var host=new Host();var original=new TipDotDailyDungeonCanUnlockDifficultyConditionNode{Instance=ReferenceInfo(id,difficulty),DifficultyList=mode==0?null:new List<Common.DailyDungeonDifficulty>{Common.DailyDungeonDifficulty.Normal,Common.DailyDungeonDifficulty.Hell}};
            var port=Bind(new PU{DungeonServices=host,DifficultyList=mode==0?null:new List<int>{0,3}},host,new Info(id,difficulty));
            original.Init();port.Init();Predicate(original,port,host,"unlock predicate "+id+"/"+difficulty+"/"+mode+"/"+bits);
            Require((original.DifficultyList==null&&port.DifficultyList==null)||original.DifficultyList.Select(x=>(int)x).SequenceEqual(port.DifficultyList),"source instance difficulty replaces the configured list");
            original.Release();port.Release();Require(host.MapCount+host.RatingCount+host.BestCount+host.UnlockCount==0,"unlock release subscriptions");
        }
    }
    static void PrepareFree(int bits)
    {
        ReferenceTipInput.Reset();ReferenceTipInput.Feature=Bit(bits,0);ReferenceTipInput.Remain=Bit(bits,1)?2:0;
        ReferenceTipInput.InMatch=Bit(bits,2);ReferenceTipInput.DailyMatch=Bit(bits,3);ReferenceTipInput.MaximumMatch=Bit(bits,4);
        ReferenceTipInput.UnlockedByDungeon[11].AddRange(new[]{Common.DailyDungeonDifficulty.Normal,Common.DailyDungeonDifficulty.Hard});
        ReferenceTipInput.UnlockedByDungeon.Add(21,new Common.PlayerUnlockedDifficultyDictSubValueWrap{Common.DailyDungeonDifficulty.Normal});ReferenceTipInput.EntryMaps[21]=14;
        if(Bit(bits,5))MeManager.MainPlayer=null;
    }
    static void FreeCounts()
    {
        foreach(int bits in Enumerable.Range(0,64))foreach(int id in new[]{-1,11,21})foreach(int map in new[]{-1,13,14})foreach(bool last in new[]{false,true})foreach(int mode in new[]{0,1,2})
        {
            PrepareFree(bits);var host=new Host();var levels=mode==0?new int[0]:mode==1?new[]{0}:new[]{1};
            var original=new TipDotDailyDungeonFreeCountCondtionNode{DungeonBattleId=id,MapClassId=map,IsOnlyLastDailyDungeon=last,DifficultyList=levels.Select(x=>(Common.DailyDungeonDifficulty)x).ToList()};
            typeof(TipDotDailyDungeonFreeCountCondtionNode).GetProperty("EnterNewDaySubscriber",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(original,ReferenceTipInput.Day);
            var port=Bind(new PF{DungeonServices=host,DungeonBattleId=id,MapClassId=map,IsOnlyLastDailyDungeon=last,DifficultyList=levels.ToList()},host,null);
            original.TipDotInfo.Data="previous";port.TipDotInfo.Data="previous";original.Init();port.Init();
            Same(original.CheckShowTip(),port.CheckShowTip(),"remaining predicate "+bits+"/"+id+"/"+map+"/"+last+"/"+mode);
            Require(original.TipDotInfo.Data==port.TipDotInfo.Data,"false branches retain previous count data");
            original.Release();port.Release();Require(host.MapCount+host.UnlockCount+host.RemainCount+host.MatchCount+host.DayCount==0&&ReferenceTipInput.Day.Handlers.Count==0,"remaining-count subscriptions disposed");
        }
        ReferenceTipInput.Reset();ReferenceTipInput.UnlockedByDungeon[11].Add(Common.DailyDungeonDifficulty.Normal);var instanceHost=new Host();
        var reference=new TipDotDailyDungeonFreeCountCondtionNode{Instance=ReferenceInfo(11,0),DifficultyList=new List<Common.DailyDungeonDifficulty>{Common.DailyDungeonDifficulty.Hell}};
        typeof(TipDotDailyDungeonFreeCountCondtionNode).GetProperty("EnterNewDaySubscriber",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(reference,ReferenceTipInput.Day);
        var instance=Bind(new PF{DungeonServices=instanceHost,DifficultyList=new List<int>{3}},instanceHost,new Info(11,0));
        reference.Init();instance.Init();Require(reference.DungeonBattleId==instance.DungeonBattleId&&reference.MapClassId==instance.MapClassId&&reference.IsOnlyLastDailyDungeon==instance.IsOnlyLastDailyDungeon,"remaining node instance fields");
        Same(reference.CheckShowTip(),instance.CheckShowTip(),"remaining instance selection");reference.Release();instance.Release();
    }
    static void EventsAndClones()
    {
        ReferenceTipInput.Reset();var host=new Host();var original=new TipDotDailyDungeonCanUnlockDifficultyConditionNode{Instance=ReferenceInfo(11,0),DifficultyList=new List<Common.DailyDungeonDifficulty>()};
        var node=Bind(new PU{DungeonServices=host,DifficultyList=new List<int>()},host,new Info(11,0));original.Init();node.Init();
        Action<Action,Action,string> compare=(emitOriginal,emitPort,name)=>{original.Dirty=0;host.Dirty.Clear();emitOriginal();emitPort();Same(original.Dirty>0,host.Dirty.Contains(node),name);};
        compare(()=>MeManager.MainPlayer.EmitRating(100,99),()=>host.EmitRating(100,99),"decreasing combat rating");
        compare(()=>MeManager.MainPlayer.EmitRating(100,100),()=>host.EmitRating(100,100),"unchanged combat rating");
        compare(()=>MeManager.MainPlayer.EmitRating(100,101),()=>host.EmitRating(100,101),"increasing combat rating");
        compare(()=>MeManager.MainPlayer.EmitUnlock(99),()=>host.EmitUnlock(99),"another dungeon unlock");
        compare(()=>MeManager.MainPlayer.EmitUnlock(11),()=>host.EmitUnlock(11),"matching dungeon unlock");
        compare(()=>MeManager.MainPlayer.EmitBest(),()=>host.EmitBest(),"any dungeon best-grade update");
        compare(()=>MeManager.MainPlayer.EmitMap(),()=>host.EmitMap(),"map-status update");
        var clone=(PU)node.Clone();clone.DifficultyList.Clear();Require(node.DifficultyList.Count==1,"unlock clone owns its difficulty list");original.Release();node.Release();
        var achievement=new PA{CheckPersonalGrade=true,CheckTopGrade=true,AchievementTypeAndParamList=new List<P.AchievementTypeAndParamItem>{new P.AchievementTypeAndParamItem{AchievementType=23,JsonParam="source"}}};
        var achievementClone=(PA)achievement.Clone();achievementClone.AchievementTypeAndParamList[0].JsonParam="changed";Require(achievement.AchievementTypeAndParamList[0].JsonParam=="source"&&achievementClone.CheckPersonalGrade&&achievementClone.CheckTopGrade,"achievement clone owns each parameter object");
        var free=new PF{DungeonBattleId=11,MapClassId=13,IsOnlyLastDailyDungeon=false,DifficultyList=new List<int>{0,1}};var freeClone=(PF)free.Clone();freeClone.DifficultyList.Clear();Require(free.DifficultyList.Count==2&&freeClone.DungeonBattleId==11&&freeClone.MapClassId==13&&!freeClone.IsOnlyLastDailyDungeon,"remaining-count clone preserves fields and owns its list");
    }
    sealed class Info:P.BaseNodeInstanceInfo,P.IDailyDungeonTipDotInstanceInfo
    {public Info(int id,int? difficulty){DungeonBattleId=id;DailyDungeonDifficulty=difficulty;}public int DungeonBattleId{get;}public int? DailyDungeonDifficulty{get;}public bool IsOnlyShowLastDailyDungeon=>true;}
    sealed class Host:P.IProfessionTipDotPlayer,P.IProfessionTipDotRules,P.IDailyDungeonAchievementTipServices,P.IDailyDungeonDifficultyTipServices,P.IDailyDungeonFreeCountTipServices,P.ITipDotNodeManager
    {
        public readonly HashSet<P.TipDotConditionNodeBase> Dirty=new HashSet<P.TipDotConditionNodeBase>();
        public readonly List<string> Calls=new List<string>();
        public Action OnAddScopeDataCollector{get;set;}public Action OnRemoveScopeDataCollector{get;set;}
        public P.TipDotNodeBase FindNodeOrCreate(P.TipDotNodeKey key)=>null;public P.TipDotNodeBase FindNode(P.TipDotNodeKey key)=>null;
        public void AddDirtyConditionNode(P.TipDotConditionNodeBase node)=>Dirty.Add(node);public void RemoveDirtyConditionNode(P.TipDotConditionNodeBase node)=>Dirty.Remove(node);
        public bool HasDungeon(int id)=>ReferenceTipInput.HasInfo;public bool IsDungeonUnlocked(int id){Calls.Add("unlock:"+id);return ReferenceTipInput.Unlocked;}public bool IsDifficultyVisible(int id,int difficulty){Calls.Add("visible:"+id+":"+difficulty);return ReferenceTipInput.Visible;}
        public bool CanClaimPersonalGrade(int id,int difficulty){Calls.Add("personal:"+id+":"+difficulty);return ReferenceTipInput.Personal;}public bool CanClaimDomainTopGrade(int id,int difficulty){Calls.Add("top:"+id+":"+difficulty);return ReferenceTipInput.Top;}
        public IReadOnlyCollection<int> GetUnlockedDifficulties(int id){Calls.Add("unlocked:"+id);return ReferenceTipInput.UnlockedByDungeon.TryGetValue(id,out var list)?list.Select(x=>(int)x).ToArray():null;}
        public bool CanUnlockDifficulty(int id,int difficulty){Calls.Add("can:"+id+":"+difficulty);return ReferenceTipInput.Possible.Contains(difficulty);}
        public bool HasPlayer=>MeManager.MainPlayer!=null;public bool IsDailyDungeonUnlocked()=>ReferenceTipInput.Feature;
        public int GetEntryMapClassId(int id)=>Parsers.Instance.DailyDungeonBattleInfoParser.Get(id).EntryMapClassId;
        public IEnumerable<int> UnlockedDungeonIds=>ReferenceTipInput.UnlockedByDungeon.Keys;
        public int CompareMapsAndReturnOrder(int current,int order,int target,out int targetOrder)=>MapUtils.MapCompareToAndReturnOrder(current,order,target,out targetOrder);
        public int RemainingCount=>ReferenceTipInput.Remain;public bool IsInGameMatch=>ReferenceTipInput.InMatch;
        public bool TryGetDailyDungeonMatch(out int id,out int difficulty){id=11;difficulty=1;return ReferenceTipInput.DailyMatch;}public bool IsMaximumDifficulty(int id,int difficulty)=>ReferenceTipInput.MaximumMatch;
        readonly List<Action> days=new List<Action>();public IDisposable SubscribeEnterNewDay(Action callback){days.Add(callback);return new ReferenceLease(()=>days.Remove(callback));}
        public event Action MapStatusUpdated;public event Action<long,long> CombatRatingChanged;public event Action<int,int,int> BestGradeUpdated;public event Action<int,int> UnlockedDifficultyUpdated;public event Action<int> RemainingCountUpdated;public event Action GameMatchUpdated;
        public int MapCount=>MapStatusUpdated?.GetInvocationList().Length??0;public int RatingCount=>CombatRatingChanged?.GetInvocationList().Length??0;public int BestCount=>BestGradeUpdated?.GetInvocationList().Length??0;public int UnlockCount=>UnlockedDifficultyUpdated?.GetInvocationList().Length??0;
        public int RemainCount=>RemainingCountUpdated?.GetInvocationList().Length??0;public int MatchCount=>GameMatchUpdated?.GetInvocationList().Length??0;public int DayCount=>days.Count;
        public void EmitMap()=>MapStatusUpdated?.Invoke();public void EmitRating(long before,long after)=>CombatRatingChanged?.Invoke(before,after);public void EmitBest()=>BestGradeUpdated?.Invoke(99,3,7);public void EmitUnlock(int id)=>UnlockedDifficultyUpdated?.Invoke(id,1);
        public int Profession=>1;public bool StartChangeProfession=>false;public bool IsProfessionUnlocked(int id)=>throw new NotSupportedException();public int GetProfessionLevel(int id)=>throw new NotSupportedException();public long GetItemAmount(int id)=>throw new NotSupportedException();
        public bool IsFunctionLimit(int function){Require(function==136,"original achievement function gate identity");Calls.Add("limit:"+function);return ReferenceTipInput.Limited;}
        public bool IsAnyCanGetAchievementReward(P.ProfessionTipDotAchievementKey key)=>throw new NotSupportedException();public bool IsAnyCanGetAchievementReward(List<P.ProfessionTipDotAchievementKey> keys)=>throw new NotSupportedException();
        public event Action<int> OnProfessionPromote{add{}remove{}}public event Action<int,int> OnProfessionChange{add{}remove{}}public event Action<int,int> OnProfessionUpgrade{add{}remove{}}public event Action<object> OnTaskAdd{add{}remove{}}
        public event Action<P.ProfessionTipDotItem,long,object> OnItemCountUpdate{add{}remove{}}public event Action<int,int> OnSkillRankRewardUpdate{add{}remove{}}public event Action<P.ProfessionTipDotItem,int,int> OnSkillRankUp{add{}remove{}}
        public event Action<Dictionary<int,int>,Dictionary<int,int>> OnSkillRankUpBatch{add{}remove{}}public event Action<int> OnRecordAlreadyGotAchievementRewardByGroupId{add{}remove{}}public event Action OnRecordAlreadyGotAchievementRewardBatch{add{}remove{}}public event Action<P.ProfessionTipDotAchievementKey> OnUpdateAchievementData{add{}remove{}}
        public List<int> GetAllAchievementGroupIds()=>new List<int>();public List<int> AchievementTypeListForShowAllInfosInSameType=>new List<int>();public void RegisterAchievementGroupLimitCondition(Action callback){}public void DeregisterAchievementGroupLimitCondition(Action callback){}
        public P.ProfessionTipDotAchievementKey CreateAchievementDataKey(int type,string json)=>throw new NotSupportedException();public List<P.ProfessionTipDotAchievementKey> GetAchievementDataKeysBySameType(P.ProfessionTipDotAchievementKey key)=>throw new NotSupportedException();
        public bool AnyPromotionRequirementCompleted()=>throw new NotSupportedException();public bool HasAvailableHigherPromotion()=>throw new NotSupportedException();public bool IsPromotionRequirementCompleted(int id)=>throw new NotSupportedException();public bool IsPromotableAndInNewRank(int id)=>throw new NotSupportedException();
        public List<int> GetAllProfessions()=>throw new NotSupportedException();public P.ProfessionTipDotBaseInfo GetProfessionBaseInfo(int id)=>throw new NotSupportedException();public bool TryGetLevelInfo(int id,int level,out P.ProfessionTipDotLevelCost info)=>throw new NotSupportedException();public long CalcAwardBadge(P.ProfessionTipDotBaseInfo info,P.IProfessionTipDotPlayer player)=>throw new NotSupportedException();
    }
}
