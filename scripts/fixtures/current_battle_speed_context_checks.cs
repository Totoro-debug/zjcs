using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.BattleSpeedUI;
using Zjcs.Offline.BattleSpeedUI;

public static class CurrentBattleSpeedContextChecks
{
    static void Require(bool value,string detail){if(!value)throw new InvalidOperationException(detail);}
    public static OfflineBattleSpeedCatalog Run()
    {
        var catalog=OfflineBattleSpeedCatalog.LoadDefault();
        var data=JsonUtility.FromJson<OfflineBattleSpeedCatalog.Data>(Resources.Load<TextAsset>("Combat/Speed/current-context").text);
        Require(catalog.StageCount==data.Stages.Length,"The complete decoded original stage scope loads");
        foreach(var row in data.Stages)
        {
            Require(catalog.TryGet(row.Id,out var actual) && (int)actual.Type==row.Type && actual.JoinInMiddle==row.JoinInMiddle,
                "Stage identity, type or join-in-middle field differs: "+row.Id);
        }
        Require(!catalog.TryGet(long.MaxValue,out var missing) && missing==null,"Unknown original stages retain TryGet failure");
        var original=new OriginalSpeedContextReference.Parser(data.Modes);
        foreach(int type in data.Stages.Select(v=>v.Type).Concat(new[]{-1,int.MaxValue}).Distinct())
        {
            Require(catalog.GetGamePlayModeByStageType((StageType)type)==original.GetGamePlayModeByStageType((StageType)type),"The unmodified current stage-mode parser differs: "+type);
            Require(catalog.IsTeamChallengeStage((StageType)type)==original.IsTeamChallengeStage((StageType)type)
                && catalog.IsDomainTeamChallengeStage((StageType)type)==original.IsDomainTeamChallengeStage((StageType)type),"Original challenge classification differs: "+type);
        }
        foreach(int level in new[]{-1,0,4,5,6,int.MaxValue})
            Require(catalog.IsAccelerateLimited(level)==!OriginalSpeedContextReference.Formula.Compare(level,data.FunctionLimit.Condition.Op,data.FunctionLimit.Condition.Level),"Official accelerate boundary differs: "+level);
        Require(catalog.IsAccelerateLimited(4) && !catalog.IsAccelerateLimited(5),"The current configured accelerate gate is exercised");
        var wrap=catalog.GetBattleAccelerateLimitText();
        Require(wrap.Key=="function_limit_level" && (int)wrap.Args[0]==data.FunctionLimit.Condition.Level
            && catalog.GetTextFormated(wrap.Key,wrap.Args).Contains("5"),"Original function restriction formatting resolves the current language entry");
        foreach(var text in data.Texts)Require(catalog.GetText(text.Key)!=text.Key,"A current restriction text was lost: "+text.Key);
        Require(catalog.GetText("{0}")=="{0}" && catalog.GetText(null)==string.Empty,"Literal format and empty localization fallback survive");
        var modes=data.Modes.Select(v=>v.GamePlayMode).Concat(new[]{12,13,20,-1,900}).Distinct().ToArray();int cases=0;
        for(int mask=0;mask<4;mask++)
        {
            int allowed=mask;
            foreach(int mode in modes)
            {
                Func<int,bool> met=id=>id==3005?(allowed&1)!=0:id==144?(allowed&2)!=0:throw new InvalidOperationException("Unexpected current condition "+id);
                var reference=new CurrentSpeedReference.Player{Condition=met};var player=new Player(met);
                var expected=CurrentSpeedReference.GameSpeedExtensions.GetValidSpeedConfig(SourceCurrentSpeedData.Create(),reference,(CurrentSpeedReference.GamePlayModeType)mode);
                var actual=BattleSpeedExtensions.GetValidSpeedConfig(catalog.Battle,player,(GamePlayModeType)mode);
                Require(actual.SequenceEqual(expected) && player.Calls.SequenceEqual(reference.Calls),"The actual current context changes original selection/order: "+mode);
                cases++;
            }
        }
        Debug.Log("Current speed context passed: "+catalog.StageCount+" original stage lookups; "+catalog.StageModeCount+" stage-mode bindings; "+cases+" source-differential selection cases; gate, classification and localized messages.");
        return catalog;
    }
    sealed class Condition:IBattleSpeedCondition
    {
        readonly int id;public Condition(int id){this.id=id;}
        public bool IsMet(IBattleSpeedPlayer player)=>((Player)player).Check(id);
    }
    sealed class Player:IBattleSpeedPlayer,IBattleSpeedConditions
    {
        readonly Func<int,bool> met;public readonly List<int> Calls=new List<int>();public Player(Func<int,bool> met){this.met=met;}
        public bool Check(int id){Calls.Add(id);return met(id);}public IBattleSpeedCondition GetCondition(int id)=>new Condition(id);
        public IBattleSpeedConditions Conditions=>this;public PlayerFightState GameState=>PlayerFightState.Fighting;
        public bool IsBattleAccelerateLimited()=>false;public T GetBlackboardDataValue<T>(BattleSpeedBlackboardKey key)=>throw new InvalidOperationException("Selection does not read blackboard data");
        public event Action<IBattleSpeedBlackboardKey,object> OnUpdateBlackboardData;
    }
}
