using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Combat.Official;

public static class BattleFrenzyTotemHarness
{
    static void Check(bool value,string message) { if(!value) throw new Exception(message); }
    static FightBattleUnitState Unit(int id,int side,int x,int y,int speed)
    {
        var unit=new FightBattleUnitState {Id=id,Side=side,CharacterType=side==1?1:2,
            Hp=1000000,MaxHp=1000000,LastMaxHp=1000000,Level=150,SubRank=5,
            MoveMask=5,X=x,Y=y,Turn=new FightTurnUnit {Id=id,Hp=1000000,Speed=speed}};
        foreach(var pair in new[]{new long[]{1,10001},new long[]{2,10003},new long[]{3,1000000},new long[]{4,speed}})
            unit.Properties.Add(new FightPropertyValue {Id=(int)pair[0],Value=pair[1]});
        return unit;
    }
    public static void Run(FightOfficialCombatCatalog catalog,FightOfficialSkillItemCatalog items,FightDamageFormula formula)
    {
        CheckNearReadyAdvance(catalog,items,formula);
        CheckSoloPlacement(catalog,items,formula);
        CheckFriendlyPlacementOrder(catalog);
        CheckBlockedAvailability(catalog,items,formula);
        int cases=0,advances=0,auras=0;
        foreach(bool pvp in new[]{false,true})
        foreach(int facing in new[]{0,1,2,3})
        foreach(int rank in new[]{1,3,7})
        foreach(int level in new[]{1,20})
        foreach(int subRank in new[]{5,26})
        {
            var owner=Unit(1,1,5,5,1000);owner.SubRank=subRank;owner.Direction=facing;
            var enemy=Unit(2,2,12,5,1);var ally=Unit(3,1,7,5,1);
            var skill=catalog.CreateSkill(12060,0,10080,rank,level,subRank,null);
            owner.Skills.Add(skill);owner.SkillState.Slots.Add(new FightSkillSlotState {Slot=0,LimitedTimes=skill.LimitedTimes});
            var checkpoint=new FightBattleCheckpoint {StageId=1001,RandomSeed=13,IsPvp=pvp,
                Grid=new FightBattleGrid {Width=20,Height=20},MaxRound=30,ResultRules=new FightBattleResultRules()};
            checkpoint.Units.Add(owner);checkpoint.Units.Add(enemy);checkpoint.Units.Add(ally);
            var runner=FightBattleExecutor.Begin(checkpoint,formula,new FightDamageSettlement(),catalog,items);
            var firstNext=checkpoint.Timeline.Entries.ToDictionary(value=>value.Id,value=>value.Next);
            var first=runner.Step(0,1).Event;
            CheckImmediateAdvances(first,checkpoint,firstNext);
            var cast=first.SkillCasts.Single(value=>value.SkillItemId==10080);
            var spawn=cast.HitSelections.SelectMany(value=>value.SpawnedUnits).Single();
            var totem=checkpoint.Units.Single(value=>value.Id==spawn.UnitId);
            Check(totem.MonsterId==3190 && totem.MasterId==owner.Id && totem.Level==level
                && Math.Abs(spawn.Delay-.65f)<.0001f
                && Math.Abs(spawn.X-owner.X)+Math.Abs(spawn.Y-owner.Y)<=4,
                "The real totem lost its selected friendly placement, summon identity or original hit time.");
            Check(totem.Statuses.Any(value=>value.ClassId==12062 && value.DurationRound==5 && !value.CanDispersed)
                && totem.Statuses.Any(value=>value.ClassId==24008)
                && totem.Statuses.Any(value=>value.ClassId==25107),
                "The totem lost its original lifespan, invisibility or range aura.");
            Check(totem.Skills.Count==1 && totem.Skills[0].EntityId==56790,
                "The original totem action skill set changed.");
            var inherited=catalog.CalculateSummonInheritance(3190,level,rank,subRank,
                owner.BaseProperties.ToDictionary(value=>value.Id,value=>value.Value));
            var standard=catalog.CalculateMonsterProps(3190,0,level,subRank);
            foreach(string name in new[]{"MaxHp","Attack","Defence","Speed"})
            {
                int property=formula.PropertyId(name);
                long expected=(standard.TryGetValue(property,out long normal)?normal:0)
                    +(inherited.Fixed.TryGetValue(property,out long fixedValue)?fixedValue:0)
                    +(inherited.Summoner.TryGetValue(property,out long additional)?additional:0);
                Check(totem.BaseProperties.Where(value=>value.Id==property).Sum(value=>value.Value)==expected,
                    "The fixed-source totem inheritance changed: "+name);
            }
            string saved=FightBattleCheckpointSerializer.Save(checkpoint);
            var restored=FightBattleCheckpointSerializer.Load(saved);
            var cold=FightBattleExecutor.Restore(restored,formula,new FightDamageSettlement(),catalog,items);
            Check(cold.Step(restored.Sequence,restored.Counter).Replayed
                && FightBattleCheckpointSerializer.Save(restored)==saved,"Restoring repeated the totem or its immediate action.");
            owner.Skills.Clear();owner.SkillState.Slots.Clear();
            var auraNext=checkpoint.Timeline.Entries.ToDictionary(value=>value.Id,value=>value.Next);
            var auraStep=runner.Step(checkpoint.Sequence,checkpoint.Counter+1).Event;
            CheckImmediateAdvances(auraStep,checkpoint,auraNext);
            var events=new List<FightBattleStepEvent> {first,auraStep};
            var auraProperties=catalog.CalculateSkillProps(24193,rank,level,subRank);
            long attackScale=auraProperties[251];
            foreach(var recipient in new[]{owner,ally})
            {
                var aura=recipient.Statuses.Single(value=>value.ClassId==24193 && value.CreatorId==totem.Id);
                Check(aura.SourceSkillRank==rank && aura.SourceSkillLevel==level
                    && aura.ResolvedProperties.Single(value=>value.Id==251).Value==attackScale,
                    "The totem aura lost its original summoned passive cultivation or attack coefficient: rank="
                    +aura.SourceSkillRank+", level="+aura.SourceSkillLevel+", scale="
                    +string.Join(",",aura.ResolvedProperties.Select(value=>value.Id+":"+value.Value))
                    +", expected="+attackScale);
                long baseAttack=recipient.BaseProperties.Where(value=>value.Id==1).Sum(value=>value.Value);
                long expectedAttack=baseAttack+(long)(baseAttack*(attackScale/10000.0));
                Check(recipient.Properties.Single(value=>value.Id==1).Value==expectedAttack,
                    "The totem aura did not apply its current cultivated attack increase.");
            }
            var unrelated=catalog.CreateStatus(24193,owner.Id,enemy.Id,
                FightStatusLifecycle.NextInstanceId(owner),56790,14472,1,level,subRank);
            FightStatusLifecycle.Apply(owner,unrelated,owner.SkillState.Round,unrelated.InstanceId);
            int homeX=owner.X,homeY=owner.Y;owner.X=19;owner.Y=19;
            FightStatusTriggerRuntime.ApplyMoveRange(totem,checkpoint.Units,catalog,new FightRandomStream(31),false);
            Check(!owner.Statuses.Any(value=>value.ClassId==24193 && value.CreatorId==totem.Id)
                && owner.Statuses.Any(value=>value.ClassId==24193 && value.CreatorId==enemy.Id),
                "Leaving the totem range retained its aura or removed another creator's status.");
            owner.X=homeX;owner.Y=homeY;
            FightStatusTriggerRuntime.ApplyMoveRange(totem,checkpoint.Units,catalog,new FightRandomStream(31),false);
            Check(owner.Statuses.Any(value=>value.ClassId==24193 && value.CreatorId==totem.Id),
                "Re-entering the original totem range did not reapply its aura.");
            for(int i=0;i<150 && !checkpoint.Finished && totem.Hp>0 && !totem.Ended;i++)
                events.Add(runner.Step(checkpoint.Sequence,checkpoint.Counter+1).Event);
            var views=events.SelectMany(value=>value.StatusViewEvents).ToArray();
            int applied=views.Count(value=>value.Kind==FightBattleStatusViewEventKind.Start
                && value.Status.ClassId==24193 && value.Status.CreatorId==totem.Id);
            Check(applied>0,"The totem did not apply its actual range property aura: case="+cases
                +" summon="+totem.Id+" views="+string.Join(",",views.Select(value=>value.Kind+":"
                    +value.Status.ClassId+":"+value.Status.CreatorId)));auras+=applied;
            int forwarded=views.Count(value=>value.Kind==FightBattleStatusViewEventKind.Start
                && value.Status.ClassId==24387 && value.Status.CreatorId==totem.Id);
            Check(forwarded>0 && events.SelectMany(value=>value.SkillCasts).Any(value=>value.ActorId==totem.Id
                && value.SkillEntityId==56790),"The totem did not execute its authored random friend action.");
            // The user confirmed that application immediately advances the next action.
            var interval=catalog.CreateStatus(24387,owner.Id,totem.Id,99999,56790,14472,1,level,subRank)
                .Components.RoundInterval;
            Check(interval!=null && !interval.HasUnsupportedFilter && interval.FastForward
                && Math.Abs(interval.RoundIntervalPercent-.2f)<.0001f
                && interval.ExcludedApplyCharacterTypes.Contains(8),
                "The original action status lost its 20% advance configuration or summon exclusion.");
            advances+=forwarded;
            Check(totem.Hp==0 || totem.Ended,"The totem survived its original five-turn lifespan.");
            Check(checkpoint.Units.All(value=>!value.Statuses.Any(status=>status.ClassId==24193
                && status.CreatorId==totem.Id)),"The expired totem left its range property aura on a friend.");
            Check(owner.Statuses.Any(value=>value.ClassId==24193 && value.CreatorId==enemy.Id),
                "Ending one totem removed another creator's property status.");
            string ended=FightBattleCheckpointSerializer.Save(checkpoint);
            var resumed=FightBattleCheckpointSerializer.Load(ended);
            var resumedBattle=FightBattleExecutor.Restore(resumed,formula,new FightDamageSettlement(),catalog,items);
            Check(resumedBattle.Step(resumed.Sequence,resumed.Counter).Replayed
                && FightBattleCheckpointSerializer.Save(resumed)==ended,
                "Restoring after the totem ended resurrected its aura or repeated an action.");
            cases++;
        }
        Console.WriteLine("Frenzy Totem: "+cases+" PVE/PVP cultivation/facing cases, "+auras
            +" aura applications, "+advances+" immediate 20-percent action advances, original lifespan and cold restore passed.");
    }

    static void CheckSoloPlacement(FightOfficialCombatCatalog catalog,FightOfficialSkillItemCatalog items,FightDamageFormula formula)
    {
        foreach(int facing in new[]{0,1,2,3})
        {
            var owner=Unit(1,1,5,5,1000);owner.Direction=facing;owner.MoveDist=4;
            var enemy=Unit(2,2,15,15,1);
            var skill=catalog.CreateSkill(12060,0,10080,7,2,5,null);
            owner.Skills.Add(skill);owner.SkillState.Slots.Add(new FightSkillSlotState {Slot=0,LimitedTimes=1});
            var checkpoint=new FightBattleCheckpoint {StageId=1001,RandomSeed=13,
                Grid=new FightBattleGrid {Width=20,Height=20},MaxRound=30,ResultRules=new FightBattleResultRules()};
            checkpoint.Units.Add(owner);checkpoint.Units.Add(enemy);
            var battle=FightBattleExecutor.Begin(checkpoint,formula,new FightDamageSettlement(),catalog,items);
            var step=battle.Step(0,1).Event;
            var cast=step.SkillCasts.Single(value=>value.SkillItemId==10080);
            var spawn=cast.HitSelections.SelectMany(value=>value.SpawnedUnits).Single();
            Check(owner.X==5 && owner.Y==5 && !step.Movements.Any(value=>value.UnitId==owner.Id),
                "A positional summon moved its caster to put its own reference inside the empty-cell range.");
            Check(Math.Abs(spawn.X-5)+Math.Abs(spawn.Y-5)==1,
                "The solo totem did not select a legal original scope cell beside its caster.");
        }
        Console.WriteLine("Frenzy Totem: four solo-caster placement cases passed without fictitious allies or approach movement.");
    }

    static void CheckFriendlyPlacementOrder(FightOfficialCombatCatalog catalog)
    {
        var source=Unit(1,1,5,5,1000);var friend=Unit(3,1,9,5,1);var enemy=Unit(2,2,6,6,1);
        var skill=catalog.CreateSkill(12060,0,10080,7,2,5,null);
        var hits=FightBattleHitCollector.CollectAll(skill,true);
        var parent=hits.Single(h=>h.EntityId==12063);
        parent.Scope=new List<FightGridPoint>{new FightGridPoint(3,0),new FightGridPoint(1,0)};
        parent.ScopeTransform=null;
        var children=new[]{hits.Single(h=>h.EntityId==12061)};
        var context=new FightHitTargetSelectionContext {Source=source,TargetingSource=source,Skill=skill,
            Units=new List<FightBattleUnitState>{source,friend,enemy},CanPlaceSummon=(h,p,ignored)=>true};
        Check(FightHitChainExecution.TrySelectNearestFriendlyCell(parent,children,context,out var selectedFriend,
            out var cell,out int index) && selectedFriend.Id==friend.Id && cell.Equals(new FightGridPoint(8,5)) && index==0,
            "Equal friendly distance did not preserve original scope order ahead of distance to the caster.");
        friend.Side=2;
        Check(FightHitChainExecution.TrySelectNearestFriendlyCell(parent,children,context,out selectedFriend,
            out cell,out index) && selectedFriend.Id==source.Id && cell.Equals(new FightGridPoint(6,5)) && index==1,
            "A hostile reference overrode the caster's valid friendly position.");
        context.CanPlaceSummon=(h,p,ignored)=>false;
        Check(!FightHitChainExecution.TrySelectNearestFriendlyCell(parent,children,context,out _,out _,out _),
            "The fully blocked totem fell back onto the caster.");
        Console.WriteLine("Frenzy Totem: all-friend selection, source inclusion, configured-cell ties and no-empty-cell rejection passed.");
    }

    static void CheckBlockedAvailability(FightOfficialCombatCatalog catalog,FightOfficialSkillItemCatalog items,FightDamageFormula formula)
    {
        var owner=Unit(1,1,5,5,1000);owner.MoveDist=4;
        var enemy=Unit(2,2,15,15,1);
        var skill=catalog.CreateSkill(12060,0,10080,7,2,5,null);skill.LimitedTimes=1;
        owner.Skills.Add(skill);owner.SkillState.Slots.Add(catalog.CreateSkillSlot(skill,4));
        var cp=new FightBattleCheckpoint {StageId=1001,RandomSeed=13,
            Grid=new FightBattleGrid {Width=20,Height=20},MaxRound=30,ResultRules=new FightBattleResultRules()};
        cp.Units.Add(owner);cp.Units.Add(enemy);
        for(int x=0;x<20;x++)for(int y=0;y<20;y++)cp.Grid.BlockedPositions.Add(new FightGridPoint(x,y));
        var battle=FightBattleExecutor.Begin(cp,formula,new FightDamageSettlement(),catalog,items);
        int before=owner.SkillState.Slots[0].LastRound;
        var blocked=battle.Step(0,1).Event;
        Check(!blocked.SkillCasts.Any(c=>c.SkillEntityId==12060) && cp.Units.Count==2
            && owner.SkillState.Slots[0].ReleasedTimes==0 && owner.SkillState.Slots[0].LastRound==before
            && new FightSkillState(owner.SkillState).CanRelease(0),
            "A blocked totem consumed its one-use allowance or four-turn cooldown.");
        string saved=FightBattleCheckpointSerializer.Save(cp);
        var restored=FightBattleCheckpointSerializer.Load(saved);
        var cold=FightBattleExecutor.Restore(restored,formula,new FightDamageSettlement(),catalog,items);
        cp.Grid.BlockedPositions.Clear();restored.Grid.BlockedPositions.Clear();
        bool cast=false;
        for(int i=0;i<10 && !cast;i++)
        {
            var step=battle.Step(cp.Sequence,cp.Counter+1).Event;
            cold.Step(restored.Sequence,restored.Counter+1);
            cast=step.SkillCasts.Any(c=>c.SkillEntityId==12060);
        }
        Check(cast && owner.SkillState.Slots[0].ReleasedTimes==1
            && FightBattleCheckpointSerializer.Save(cp)==FightBattleCheckpointSerializer.Save(restored),
            "The totem did not become available after a legal cell opened, or its cold continuation diverged.");
        Console.WriteLine("Frenzy Totem: blocked four-turn cooldown and one-use allowance retained; unblocked cast and cold continuation passed.");
    }

    static void CheckNearReadyAdvance(FightOfficialCombatCatalog catalog,FightOfficialSkillItemCatalog items,FightDamageFormula formula)
    {
        var owner=Unit(1,1,5,5,1799);
        var enemy=Unit(2,2,12,5,1581);
        var skill=catalog.CreateSkill(12060,0,10080,7,2,5,null);
        owner.Skills.Add(skill);
        owner.SkillState.Slots.Add(new FightSkillSlotState {Slot=0,LimitedTimes=skill.LimitedTimes});
        var state=new FightBattleCheckpoint {StageId=1001,RandomSeed=13,Grid=new FightBattleGrid {Width=20,Height=20},
            MaxRound=30,ResultRules=new FightBattleResultRules()};
        state.Units.Add(owner);state.Units.Add(enemy);
        var runner=FightBattleExecutor.Begin(state,formula,new FightDamageSettlement(),catalog,items);
        runner.Step(state.Sequence,state.Counter+1);
        owner.Skills.Clear();owner.SkillState.Slots.Clear();
        for(int i=0;i<8;i++)
        {
            var previous=state.Timeline.Entries.ToDictionary(e=>e.Id,e=>e.Next);
            var step=runner.Step(state.Sequence,state.Counter+1).Event;
            CheckImmediateAdvances(step,state,previous);
            if(!step.StatusViewEvents.Any(v=>v.OwnerId==1 && v.Status.ClassId==24387
                && v.Kind==FightBattleStatusViewEventKind.Start))continue;
            // The current official FightStatusRoundChangeCfg retains the full
            // interval deduction; FightRoundDriverComponent keeps this raw queue time.
            long queued=state.Timeline.Entries.Single(e=>e.Id==1).Next;
            Check(state.Timeline.Current==4658505 && previous[1]==4715356 && queued==4243820,
                "The live-speed totem discarded its official excess advance.");
            string saved=FightBattleCheckpointSerializer.Save(state);
            var restored=FightBattleCheckpointSerializer.Load(saved);
            var cold=FightBattleExecutor.Restore(restored,formula,new FightDamageSettlement(),catalog,items);
            var warmStep=runner.Step(state.Sequence,state.Counter+1).Event;
            var coldStep=cold.Step(restored.Sequence,restored.Counter+1).Event;
            Check(warmStep.ActorId==1 && coldStep.ActorId==1 && state.Timeline.Current==queued
                && FightBattleCheckpointSerializer.Save(state)==FightBattleCheckpointSerializer.Save(restored),
                "Restoring an excess advance changed its queued actor, clock or settled state.");
            Console.WriteLine("Frenzy Totem near-ready full advance and cold restoration passed.");
            return;
        }
        throw new Exception("The live-speed totem did not reach its near-ready recipient.");
    }

    static void CheckImmediateAdvances(FightBattleStepEvent step,FightBattleCheckpoint state,
        Dictionary<int,long> originalNext)
    {
        foreach(var view in step.StatusViewEvents.Where(value=>value.Kind==FightBattleStatusViewEventKind.Start
            && value.Status.ClassId==24387))
        {
            var owner=state.Units.Single(unit=>unit.Id==view.OwnerId);
            var current=owner.Statuses.SingleOrDefault(status=>status.InstanceId==view.Status.InstanceId);
            Check(current==null || current.Components.RoundInterval.TriggeredCount==1,
                "Inspiration did not execute once during its application step.");
            long baseline=owner.Id==step.ActorId?state.Timeline.Current+owner.Turn.IntervalTicks:originalNext[owner.Id];
            long delta=(long)Math.Round((double).2f*owner.Turn.IntervalTicks,MidpointRounding.AwayFromZero);
            long expected=baseline-delta;
            var entry=state.Timeline.Entries.Single(value=>value.Id==owner.Id);
            Check(entry.Next==expected,"Inspiration did not immediately advance the next action by its original 20 percent: "
                +owner.Id+" actual="+entry.Next+" expected="+expected);
        }
    }
}
