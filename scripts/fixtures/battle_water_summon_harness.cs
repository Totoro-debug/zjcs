using System;
using System.Linq;
using Zjcs.Combat.Official;

public static class BattleWaterSummonHarness
{
    static void Check(bool value, string message) { if (!value) throw new Exception(message); }
    static FightBattleUnitState Unit(int id, int side, int x, int y, int speed)
    {
        var unit = new FightBattleUnitState { Id=id, Side=side, CharacterType=side==1?1:2,
            Hp=1000000, MaxHp=1000000, LastMaxHp=1000000, Level=150, SubRank=5,
            MoveMask=5, X=x, Y=y, Turn=new FightTurnUnit {Id=id,Hp=1000000,Speed=speed} };
        foreach (var pair in new[] { new long[] {1,10001},new long[] {2,10003},new long[] {3,1000000},new long[] {4,speed} })
            unit.Properties.Add(new FightPropertyValue {Id=(int)pair[0],Value=pair[1]});
        return unit;
    }
    public static void Run(FightOfficialCombatCatalog catalog, FightOfficialSkillItemCatalog items, FightDamageFormula formula)
    {
        int cases=0, cures=0;
        foreach (bool pvp in new[]{false,true})
        foreach (bool areaFixture in new[]{false,true})
        foreach (int direction in new[]{0,1,2,3})
        foreach (int rank in new[]{1,3,7})
        foreach (int level in new[]{1,20})
        foreach (int subRank in new[]{5,25,26,40})
        {
            var actor=Unit(1,1,5,5,1000);var enemy=Unit(2,2,8,5,1);
            actor.SubRank=subRank;
            var ally=Unit(3,1,5,6,1);ally.Hp=ally.Turn.Hp=200000;
            actor.Direction=direction;actor.Hp=actor.Turn.Hp=500000;
            var definition=catalog.CreateSkill(10840,0,10071,rank,level,actor.SubRank,null);
            actor.Skills.Add(definition);actor.SkillState.Slots.Add(new FightSkillSlotState {Slot=0,LimitedTimes=definition.LimitedTimes});
            var checkpoint=new FightBattleCheckpoint {StageId=1001,RandomSeed=13,IsPvp=pvp,
                Grid=new FightBattleGrid {Width=20,Height=20},MaxRound=20,ResultRules=new FightBattleResultRules()};
            checkpoint.Units.Add(actor);checkpoint.Units.Add(enemy);checkpoint.Units.Add(ally);
            var runner=FightBattleExecutor.Begin(checkpoint,formula,new FightDamageSettlement(),catalog,items);
            var first=runner.Step(0,1).Event;
            var cast=first.SkillCasts.Single(value=>value.SkillItemId==10071);
            var spawn=cast.HitSelections.Single(value=>value.HitEntityId==10841).SpawnedUnits.Single();
            var water=checkpoint.Units.Single(unit=>unit.Id==spawn.UnitId);
            Check(water.MonsterId==3184 && water.MasterId==actor.Id && water.Level==level
                && Math.Abs(spawn.X-actor.X)+Math.Abs(spawn.Y-actor.Y)==2 && Math.Abs(spawn.Delay-.6f)<.0001f,
                "Original water summon identity, source cultivation, offset or hit time changed.");
            var inherited=catalog.CalculateSummonInheritance(3184,level,rank,actor.SubRank,
                actor.Properties.ToDictionary(value=>value.Id,value=>value.Value));
            var standard=catalog.CalculateMonsterProps(3184,0,level,actor.SubRank);
            if(subRank>=26)
            {
                long authoredBase=level==1?1739254L:1766720L;
                long authoredRank=rank==1?2400L:rank==3?5700L:14400L;
                long authoredFixed=(long)((long)(authoredBase*(authoredRank/10000.0))*(7600/10000.0));
                Check(inherited.Fixed[3]==authoredFixed,
                    "High cultivation inherited the historical curve instead of current official curve 1875.");
            }
            foreach (string name in new[]{"MaxHp","Attack","Defence","Speed"})
            {
                int property=formula.PropertyId(name);
                long expected=(standard.TryGetValue(property,out long normal)?normal:0)
                    +(inherited.Fixed.TryGetValue(property,out long fixedValue)?fixedValue:0)
                    +(inherited.Summoner.TryGetValue(property,out long added)?added:0);
                Check(water.BaseProperties.Where(value=>value.Id==property).Sum(value=>value.Value)==expected,
                    "Water summon inheritance changed: "+name);
            }
            Check(water.Statuses.Any(status=>status.ClassId==10842 && status.DurationRound==5 && !status.CanDispersed)
                && water.Statuses.Any(status=>status.ClassId==24008),"Water summon lost its lifespan or invisibility.");
            Check(water.Skills.OrderBy(value=>value.Slot).Select(value=>value.EntityId).SequenceEqual(new[]{16250,16260}),
                "The original single-target and area cure skill set changed.");
            foreach (var skill in water.Skills)
            {
                var original=catalog.CalculateSkillProps(skill.EntityId,1,level,water.SubRank);
                var expected=catalog.CalculateSkillPropsOnBattle(skill.EntityId,1,level,water.SubRank,pvp);
                foreach (var property in expected)
                    Check(skill.Properties.Single(value=>value.Id==property.Key).Value==property.Value,
                        "Summoned skill missed its authored on-battle property scaling.");
                if(pvp) Check(expected[210]==(long)(original[210]*(3333/10000.0)),
                    "The original 33.33% PVP cure coefficient changed.");
            }
            string saved=FightBattleCheckpointSerializer.Save(checkpoint);
            var restored=FightBattleCheckpointSerializer.Load(saved);
            var cold=FightBattleExecutor.Restore(restored,formula,new FightDamageSettlement(),catalog,items);
            Check(cold.Step(restored.Sequence,restored.Counter).Replayed && FightBattleCheckpointSerializer.Save(restored)==saved,
                "Restoring repeated the water summon or its immediate round.");
            // Isolate the one summon lifespan while retaining its actual AI and healing skills.
            actor.Skills.Clear();actor.SkillState.Slots.Clear();
            actor.Statuses.Add(catalog.CreateStatus(24150,actor.Id,enemy.Id,90001,0,10071,rank,level,actor.SubRank));
            actor.Statuses.Add(catalog.CreateStatus(24070,actor.Id,actor.Id,90002,0,10071,rank,level,actor.SubRank));
            // Isolate the second skill as well as exercising the confirmed original slot order.
            if(areaFixture) { water.Skills.RemoveAll(skill=>skill.Slot==0);water.SkillState.Slots.RemoveAll(slot=>slot.Slot==0); water.Hp=water.Turn.Hp=Math.Max(1,water.MaxHp/4); }
            int hits=first.DamageEvents.Count(value=>value.SourceId==water.Id && value.IsCure);
            int single=0,area=0;
            for(int i=0;i<100 && !checkpoint.Finished && water.Hp>0 && !water.Ended;i++)
            {
                var healthBefore=checkpoint.Units.Where(unit=>unit.Side==water.Side && unit.Hp>0 && !unit.Ended)
                    .ToDictionary(unit=>unit.Id,unit=>Tuple.Create(unit.Hp,unit.MaxHp));
                var cureSource=water.Properties.ToDictionary(value=>value.Id,value=>value.Value);
                var cureTargets=checkpoint.Units.ToDictionary(unit=>unit.Id,
                    unit=>unit.Properties.ToDictionary(value=>value.Id,value=>value.Value));
                var nextSkillState=FightBattleCheckpointSerializer.Load(FightBattleCheckpointSerializer.Save(checkpoint))
                    .Units.Single(unit=>unit.Id==water.Id).SkillState;
                var nextSkills=new FightSkillState(nextSkillState);
                nextSkills.BeginRound(water.Turn.ActionRound+1);
                bool firstReady=!areaFixture && nextSkills.CanRelease(0) && nextSkills.LeftCooldown(0)<=0;
                var step=runner.Step(checkpoint.Sequence,checkpoint.Counter+1).Event;
                foreach(var selected in step.SkillCasts.Where(value=>value.ActorId==water.Id && value.Slot>=0))
                    Check(!firstReady || selected.Slot==0,
                        "The water summon skipped the first available skill in its original slot order.");
                foreach(var hit in step.DamageEvents.Where(value=>value.SourceId==water.Id && value.IsCure))
                {
                    Check((hit.SkillEntityId==16250 || hit.SkillEntityId==16260) && hit.DamageValue>=0
                        && hit.AfterHp>=hit.BeforeHp && hit.AfterHp<=hit.MaxHp,
                        "Original water cure became damage or exceeded maximum HP.");
                    // The shared formula has its own arithmetic tests. Verify this
                    // summon routes the current child cultivation/PVP properties,
                    // caster properties and actual target into that same formula.
                    var cureProperties=new System.Collections.Generic.Dictionary<int,long>(cureSource);
                    foreach(var property in catalog.CalculateSkillPropsOnBattle(hit.SkillEntityId,1,level,water.SubRank,pvp))
                        cureProperties[property.Key]=(cureProperties.TryGetValue(property.Key,out long current)?current:0)+property.Value;
                    Check(formula.PropertyId("SkillCureByHp")==210,"Original water healing property changed.");
                    var expectedCure=formula.CalculateCure(cureProperties,cureTargets[hit.TargetId],210,170);
                    Check(hit.HasDamageValue && hit.DamageValue==expectedCure.Cure
                        && hit.AbsoluteDamage==expectedCure.AbsoluteCure
                        && hit.AfterHp==Math.Min(hit.MaxHp,hit.BeforeHp+expectedCure.Cure),
                        "Water healing did not settle the current cultivated coefficient, fixed cure, modifiers or HP cap: "
                        +hit.SkillEntityId+" actual="+hit.DamageValue+" expected="+expectedCure.Cure);
                    if (hit.TargetId==actor.Id)
                        Check(!actor.Statuses.Any(status=>status.ClassId==24150)
                            && actor.Statuses.Any(status=>status.ClassId==24070),
                            "Water cure did not disperse the original negative status while retaining the positive effect.");
                    if(hit.SkillEntityId==16250)
                    {
                        var selected=healthBefore[hit.TargetId];
                        Check(healthBefore.Values.All(value=>(decimal)selected.Item1*value.Item2
                            <=(decimal)value.Item1*selected.Item2),"Dew did not select the lowest-health ally.");
                        single++;
                    }
                    else area++;
                    hits++;
                }
            }
            Check(hits>0,"The real water summon did not heal its injured owner; first="+string.Join(",",first.SkillCasts.Select(value=>value.SkillEntityId))+" owner="+actor.Hp+" summon="+water.Hp+" round="+water.SkillState.Round+" finished="+checkpoint.Finished);
            Check(areaFixture ? area>0 : single>0,"The isolated original healing skill was not executed.");
            Check(water.Hp==0 || water.Ended,"The water summon survived the original five-turn lifespan.");
            cures+=hits;cases++;
        }
        Console.WriteLine("Water summon: "+cases+" PVE/PVP cultivation/facing cases, "+cures+" actual cures, inherited properties, skill set, lifespan and cold restore passed.");
    }
}
