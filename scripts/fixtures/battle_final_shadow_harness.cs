using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Combat.Official;

public static class BattleFinalShadowHarness
{
    static void Need(bool value, string message)
    { if (!value) throw new InvalidOperationException("Final Shadow: " + message); }

    public static string Run(FightOfficialCombatCatalog catalog, FightDamageFormula formula,
        FightOfficialSkillItemCatalog items)
    {
        int cases = 0;
        foreach (int rank in new[] { 1, 3, 7 })
        foreach (int level in new[] { 1, 2, 20 })
        foreach (bool pvp in new[] { false, true })
        foreach (bool partial in new[] { false, true })
        foreach (bool foreign in new[] { false, true })
        {
            Verify(catalog, formula, items, rank, level, pvp, partial, foreign, true, false);
            cases++;
        }
        Verify(catalog, formula, items, 3, 2, false, false, false, false, false);
        Verify(catalog, formula, items, 3, 2, false, false, true, true, true);
        Verify(catalog, formula, items, 3, 2, false, false, true, true, false, true);
        Verify(catalog, formula, items, 3, 2, true, false, true, true, false, true);
        return "Final Shadow passed: " + cases
            + " cultivated PVE/PVP cases, primary-before-erosion order, all remaining ticks, foreign sources, large-target priority, expiry, fatal hit and restore.";
    }

    static void Verify(FightOfficialCombatCatalog catalog, FightDamageFormula formula,
        FightOfficialSkillItemCatalog items, int rank, int level, bool pvp, bool partial,
        bool foreign, bool erosion, bool fatal, bool large = false)
    {
        var actor = Unit(1, 1, 5, 1000, 1000, formula);
        var target = Unit(2, 2, 7, 1000, 900, formula);
        var other = Unit(3, 1, 4, 1500, 1, formula);
        other.Turn.RoundType = 1;
        var active = catalog.CreateSkill(11750, 0, 10078, rank, level, 5,
            Props(catalog.CalculateSkillProps(11750, rank, level, 5)));
        active.ResetCooldownAtStart = true; active.LimitedTimes = 1;
        actor.Skills.Add(active); actor.SkillState.Slots.Add(catalog.CreateSkillSlot(active, 0));
        var state = new FightBattleCheckpoint { StageId = 1, MaxRound = 10, RandomSeed = 13,
            IsPvp = pvp, Grid = new FightBattleGrid { Width = 16, Height = 16, DefaultGroundType = 2 } };
        state.Units.AddRange(new[] { actor, target, other });
        if (large)
        {
            target.BodyOffsets.AddRange(new[] { new FightGridPoint(1, 0),
                new FightGridPoint(0, 1), new FightGridPoint(1, 1) });
            state.Units.Add(Unit(4, 2, 6, 1000, 1, formula));
        }
        if (erosion)
        {
            target.Statuses.Add(catalog.CreateStatus(24474, 2, 1, 1001, 11390, 10064,
                rank, level, 5, actor.Properties));
            if (foreign) target.Statuses.Add(catalog.CreateStatus(24472, 2, 3, 1002, 25073, 10585,
                rank, level, 5, other.Properties));
        }
        var slow = catalog.CreateStatus(24150, 2, 1, 1003, 11750, 10078,
            rank, level, 5, actor.Properties);
        target.Statuses.Add(slow);
        if (fatal) target.Hp = target.Turn.Hp = 1;
        var battle = FightBattleExecutor.Begin(state, formula, new FightDamageSettlement(), catalog, items);
        var statuses = target.Statuses.Where(s => s.ClassId == 24474 || s.ClassId == 24472).ToArray();
        if (partial) foreach (var status in statuses) status.RoundStartTriggeredCount = 1;
        var expected = statuses.ToDictionary(s => s.ApplyingSkillItemId,
            s => FightStatusLifecycle.RoundStartRemainingCount(s));
        var clone = FightBattleCheckpointSerializer.Load(FightBattleCheckpointSerializer.Save(state));
        var resumed = FightBattleExecutor.Restore(clone, formula, new FightDamageSettlement(), catalog, items);
        var step = battle.Step(state.Sequence, state.Counter + 1).Event;
        resumed.Step(clone.Sequence, clone.Counter + 1);
        Need(FightBattleCheckpointSerializer.Save(state) == FightBattleCheckpointSerializer.Save(clone),
            "cold continuation changed main damage, erosion, remaining counts or random state");
        Need(step.ActorId == 1 && step.DamageEvents.Count > 0, "the actual primary cast did not execute first");
        var main = step.DamageEvents[0];
        Need(main.SourceId == 1 && main.TargetId == 2 && main.SkillItemId == 10078
            && main.SkillEntityId == 11750 && main.HitEntityId == 11751 && main.DamageEntityId == 11752
            && main.ElementType == 104 && main.DamageType == 1 && !main.IsCure && !main.TrueDamage
            && main.Damage < 0, "the original main dark hit or its ordering changed");
        var children = step.SkillCasts.Where(c => c.SkillEntityId == 12560 || c.SkillEntityId == 12540).ToArray();
        if (!erosion || fatal)
            Need(children.Length == 0 && step.DamageEvents.Count == 1,
                "a missing erosion or an already defeated target generated periodic damage");
        else
        {
            Need(children.Length == expected.Values.Sum(), "the cast did not immediately consume every remaining erosion tick");
            foreach (var status in statuses)
            {
                int item = status.ApplyingSkillItemId;
                int source = status.CreatorId;
                int childEntity = item == 10064 ? 12560 : 12540;
                var sourceUnit = state.Units.Single(u => u.Id == source);
                var props = sourceUnit.Properties.ToDictionary(pair => pair.Id, pair => pair.Value);
                foreach (var pair in catalog.CalculateSkillPropsOnBattle(childEntity, rank, level, 5, pvp))
                    props[pair.Key] = pair.Value;
                var expectedDamage = formula.Calculate(new FightDamageFormulaRequest {
                    SourceProps = props,
                    TargetProps = target.Properties.ToDictionary(pair => pair.Id, pair => pair.Value),
                    SkillDamageBasicPropType = 1, SkillDamagePropType = 200, SkillDamageFixedPropType = 190,
                    SourceType = 1, TargetType = 1,
                    SourceLevel = 50, TargetLevel = 50, SourceSubRank = 5, TargetSubRank = 5,
                    SourceElementType = 104, IsPvp = pvp }, new FightDamageTypeData()).Damage;
                var own = children.Where(c => c.SkillItemId == item).ToArray();
                Need(own.Length == expected[item], "an erosion family lost its remaining invocation budget");
                foreach (var child in own)
                {
                    var hit = step.DamageEvents.Single(h => child.DamageEventIds.Contains(h.DamageId));
                    Need(child.ActorId == source && child.Slot < 0 && hit.SourceId == source && hit.TargetId == 2
                        && hit.SkillItemId == item && hit.DamageType == 1 && hit.ElementType == 104
                        && hit.DamageEntityId == 10027 && hit.Damage == expectedDamage
                        && !hit.TrueDamage && !hit.IsCure,
                        "a forced erosion lost its original creator, cultivation or ordinary dark damage");
                    Need(step.DamageEvents.IndexOf(hit) > 0 && hit.BeforeHp < main.BeforeHp,
                        "erosion settled before the main dark damage");
                }
                Need(!target.Statuses.Contains(status), "exhausted erosion remained active");
            }
        }
        if (!fatal) Need(target.Statuses.Any(s => s.ClassId == slow.ClassId), "an unrelated debuff was consumed as erosion");
        string saved = FightBattleCheckpointSerializer.Save(state);
        Need(battle.Step(state.Sequence, state.Counter).Replayed
            && FightBattleCheckpointSerializer.Save(state) == saved,
            "replaying the cast consumed or invoked erosion twice");
    }

    static List<FightPropertyValue> Props(IReadOnlyDictionary<int, long> values) =>
        values.Select(p => new FightPropertyValue { Id = p.Key, Value = p.Value }).ToList();

    static FightBattleUnitState Unit(int id, int side, int x, int attack, int speed, FightDamageFormula formula)
    {
        var unit = new FightBattleUnitState { Id = id, Side = side, X = x, Y = 5, CharacterType = 1,
            Profession = 16, Level = 50, SubRank = 5, Hp = 1000000000, MaxHp = 1000000000,
            LastMaxHp = 1000000000, MoveMask = 5 };
        unit.Turn.Id = id; unit.Turn.Hp = unit.Hp; unit.Turn.Speed = speed;
        var values = new Dictionary<string, long> { { "MaxHp", unit.MaxHp }, { "Attack", attack },
            { "Defence", 10 }, { "Speed", speed }, { "CritAvoidPercent", 10000 } };
        foreach (string name in new[] { "BaseCritRatePercentValue", "BaseCritAvoidPercentValue", "BaseBlockPercentValue",
            "BaseBlockAvoidPercentValue", "BaseElementAdd", "BaseElementReduce", "BaseElementMaster",
            "BaseElementResistance", "BaseKongFuMaster", "BaseKongFuResistance", "BaseEffectRate", "BaseEffectDodge" })
            values[name] = 10000;
        foreach (var value in values) unit.Properties.Add(new FightPropertyValue { Id = formula.PropertyId(value.Key), Value = value.Value });
        return unit;
    }
}
