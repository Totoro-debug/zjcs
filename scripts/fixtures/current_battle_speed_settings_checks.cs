using System;
using System.Collections.Generic;
using System.Linq;
using CurrentSpeedReference;
using Zjcs.Combat.Official;
public static class CurrentBattleSpeedSettingsChecks
{
    static void Require(bool value,string detail) {if(!value) throw new InvalidOperationException(detail);}
    static int cases;
    static void Compare(BattleSettings input,int mode,Func<int,bool> met)
    {
        var actual=new FightBattleSpeedSettings();actual.Speeds.AddRange(input.Speeds.Select(v=>(double)v));
        foreach(var row in input.PlayModeSpeeds)
        {
            var copy=new FightBattleSpeedMode{Type=(int)row.Type};
            foreach(var entry in row.Speeds)
            {var item=new FightBattleSpeedEntry{Index=entry.SpeedIndex};item.Conditions.AddRange(entry.Conditions);copy.Speeds.Add(item);}
            actual.Modes.Add(copy);
        }
        var player=new Player{Condition=met};var calls=new List<int>();
        List<float> expected=null;List<int> selected=null;Exception referenceError=null,actualError=null;
        try {expected=input.GetValidSpeedConfig(player,(GamePlayModeType)mode);} catch(Exception e) {referenceError=e;}
        try {selected=actual.Resolve(mode,id=>{calls.Add(id);return met(id);});} catch(Exception e) {actualError=e;}
        Require(referenceError?.GetType()==actualError?.GetType(),"Official speed exception boundary differs for mode "+mode);
        Require(player.Calls.SequenceEqual(calls),"Official speed condition order/short circuit differs for mode "+mode);
        if(referenceError==null) Require(expected.Select(v=>(double)v).SequenceEqual(selected.Select(i=>actual.Speeds[i])),"Official speed selection/order/duplicates differ for mode "+mode);
        cases++;
    }
    static GamePlayModeBattleSpeed Mode(int type,params GamePlayModeSpeed[] speeds)
    {return new GamePlayModeBattleSpeed{Type=(GamePlayModeType)type,Speeds=new List<GamePlayModeSpeed>(speeds)};}
    static GamePlayModeSpeed Entry(int index,params int[] conditions)
    {return new GamePlayModeSpeed{SpeedIndex=index,Conditions=new List<int>(conditions)};}
    static BattleSettings Input(params GamePlayModeBattleSpeed[] modes)
    {return new BattleSettings{Speeds=new List<float>{1,1.5f,2,2.5f},PlayModeSpeeds=new List<GamePlayModeBattleSpeed>(modes)};}
    public static int Run()
    {
        cases=0;
        for(int mask=0;mask<4;mask++)
        {
            int allowed=mask;
            foreach(int mode in new[]{0,12,13,20,-1,900})
                Compare(SourceCurrentSpeedData.Create(),mode,id=>id==3005?(allowed&1)!=0:id==144?(allowed&2)!=0:throw new InvalidOperationException("Unexpected current condition "+id));
        }
        Compare(Input(),9,id=>true);
        Compare(Input(Mode(0,Entry(1))),9,id=>true);
        Compare(Input(Mode(0,Entry(0)),Mode(9)),9,id=>true);
        Compare(Input(Mode(0),Mode(9,Entry(2))),15,id=>true);
        Compare(Input(Mode(9,Entry(1,10))),9,id=>false);
        Compare(Input(Mode(9,Entry(2),Entry(2),Entry(0))),9,id=>true);
        Compare(Input(Mode(9),Mode(9,Entry(3))),9,id=>true);
        Compare(Input(Mode(9,Entry(400,10))),9,id=>false);
        Compare(Input(Mode(9,Entry(400,10))),9,id=>true);
        Compare(Input(Mode(9,Entry(1,101,102,103),Entry(2,104))),9,id=>id!=102);
        var missingEvaluator=new FightBattleSpeedSettings();missingEvaluator.Speeds.Add(1);
        missingEvaluator.Modes.Add(new FightBattleSpeedMode{Type=0,Speeds={new FightBattleSpeedEntry{Conditions={12}}}});
        Require(missingEvaluator.Resolve(0,null).Count==0,"Missing desktop evaluator does not unlock a conditional speed");
        return cases;
    }
}
