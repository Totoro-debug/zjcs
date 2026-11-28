using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Combat.Official;

public static class BattleShadowRevengeHarness
{
    static void Check(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }

    static FightBattleCheckpoint Fixture(FightOfficialCombatCatalog catalog, FightDamageFormula formula,
        int rank, int level, int subRank, bool pvp, int facing, bool victory)
    {
        var cp = new FightBattleCheckpoint { StageId = 1, MaxRound = 20, RandomSeed = 13,
            IsPvp = pvp, ResultRules = new FightBattleResultRules(),
            Grid = new FightBattleGrid { Width = 12, Height = 12, DefaultGroundType = 2 } };
        var authored = catalog.CreateSkill(12030, 0, 10001, 1, 1, subRank, null);
        for (int id = 1; id <= 3; id++)
        {
            long hp = id == 3 ? 1000000 : 1000;
            int speed = id == 2 ? 1000 : id == 1 ? 900 : 100;
            var u = new FightBattleUnitState { Id = id, Side = id == 2 ? 2 : 1,
                CharacterType = 1, X = 4 + id, Y = 5, Hp = hp, MaxHp = hp, LastMaxHp = hp,
                Level = level, SubRank = subRank, Direction = facing };
            int offset = id - 1;
            u.X = 5 + (facing == 0 ? offset : facing == 2 ? -offset : 0);
            u.Y = 5 + (facing == 1 ? offset : facing == 3 ? -offset : 0);
            u.Turn.Id = id; u.Turn.Hp = hp; u.Turn.Speed = speed;
            u.Properties.Add(new FightPropertyValue { Id = formula.PropertyId("MaxHp"), Value = hp });
            u.Properties.Add(new FightPropertyValue { Id = formula.PropertyId("Speed"), Value = speed });
            if (id != 3)
            {
                var skill = new FightBattleSkillDefinition { EntityId = 990800 + id, Slot = 0,
                    TargetType = 1, CanTriggerChild = true, Duration = 1, ActionDuration = 1,
                    BlockingTargetActionTypes = new List<int>(authored.BlockingTargetActionTypes) };
                for (int x = -4; x <= 4; x++) for (int y = -4; y <= 4; y++)
                    skill.Range.Add(new FightGridPoint(x, y));
                skill.Hits.Add(new FightBattleHitDefinition { EntityId = 990900 + id, DamageId = 990900 + id,
                    DamageType = id == 2 ? 8 : 2, HasCustomDamage = true,
                    CustomDamage = id == 2 || victory ? 2000 : 100 });
                if (id == 2) skill.Hits.Add(new FightBattleHitDefinition { EntityId = 990910 + id,
                    DamageId = 990910 + id, DamageType = 8, HasCustomDamage = true, CustomDamage = 2000, Delay = .1f });
                u.Skills.Add(skill);
                u.SkillState.Slots.Add(new FightSkillSlotState { Slot = 0, LimitedTimes = 1, Cooldown = id == 1 ? 2 : 0 });
            }
            cp.Units.Add(u);
        }
        cp.Units[0].Statuses.Add(catalog.CreateStatus(25065, 1, 1, 1058601, 25065, 10586, rank, level, subRank));
        return cp;
    }

    public static void Run(FightOfficialCombatCatalog catalog, FightDamageFormula formula,
        FightOfficialSkillItemCatalog items)
    {
        int cases = 0;
        foreach (bool pvp in new[] { false, true }) foreach (int facing in new[] { 0, 1, 2, 3 })
        foreach (int rank in new[] { 1, 3, 7 }) foreach (int level in new[] { 1, 20 })
        foreach (int subRank in new[] { 5, 26 }) foreach (bool victory in new[] { false, true })
        {
            var cp = Fixture(catalog, formula, rank, level, subRank, pvp, facing, victory);
            var runner = FightBattleExecutor.Begin(cp, formula, new FightDamageSettlement(), catalog, items);
            var first = runner.Step(cp.Sequence, cp.Counter + 1).Event;
            var hero = cp.Units[0]; var enemy = cp.Units[1];
            Check(first.ActorId == 2 && hero.Hp == 1, "Fatal attack did not preserve one HP.");
            var root = hero.Statuses.Single(s => s.ClassId == 25065);
            var form = hero.Statuses.Single(s => s.ClassId == 24301);
            var boost = hero.Statuses.Single(s => s.ClassId == 24300);
            Check(root.HpLimitTriggeredCount == 1 && first.DamageEvents.Count == 2
                && first.DamageEvents[1].DamageValue == 0 && first.DamageEvents[1].Damage == 0,
                "Immediate form did not block the second hit, or consumed fatal prevention twice.");
            Check(new FightSkillState(hero.SkillState).LeftCooldown(0) == 0,
                "Fatal response did not reduce active cooldown by two rounds exactly once.");
            Check(!catalog.CanStartAction(hero, 5), "Original spectral mutex allowed healing.");
            Check(!FightBattleTargeting.Select(enemy, cp.Units, 1, skill: enemy.Skills[0]).Contains(hero)
                && FightBattleTargeting.IsSelectable(hero), "Spectral primary exclusion removed the living unit itself.");
            var area = new FightBattleHitDefinition { TargetMode = 1, Anchor = 1 };
            for (int x = -4; x <= 4; x++) for (int y = -4; y <= 4; y++)
                area.Scope.Add(new FightGridPoint(x, y));
            Check(FightBattleTargeting.SelectScopeTargets(enemy, cp.Units, enemy.Skills[0], cp.Units[2], area).Contains(hero),
                "Primary exclusion incorrectly removed the form from secondary area targets.");
            Check(!form.CanDispersed && form.SourceSkillRank == rank && form.SourceSkillLevel == level
                && form.SourceSubRank == subRank && boost.Components.HitApplyDamage.AddPercentPropertyId == 231,
                "Form or damage modifier lost the secret's original cultivation/configuration.");
            // A second unconsumed prevention must not intercept the direct death component.
            hero.Statuses.Add(catalog.CreateStatus(25013, 1, 1, 1058602, 25013, 10518, 1, 1, subRank));
            string beforeOwnTurn = FightBattleCheckpointSerializer.Save(cp);
            cp = FightBattleCheckpointSerializer.Load(beforeOwnTurn);
            runner = FightBattleExecutor.Restore(cp, formula, new FightDamageSettlement(), catalog, items);
            hero = cp.Units[0];
            FightBattleStepEvent own = null;
            for (int i = 0; i < 30 && !cp.Finished; i++)
            {
                var step = runner.Step(cp.Sequence, cp.Counter + 1).Event;
                if (step.ActorId == 1) { own = step; break; }
            }
            Check(own != null && own.SkillCasts.Exists(c => c.ActorId == 1),
                "Spectral form prevented its own action after cooldown reduction/restore.");
            Check(!hero.Statuses.Exists(s => s.ClassId == 24301), "Form survived its owner's turn end.");
            if (victory) Check(cp.Finished && cp.Outcome.Won && hero.Hp == 1
                && !hero.Statuses.Exists(s => s.ClassId == 24000), "Winning action still applied the end-of-form death.");
            else Check(hero.Hp == 0 && hero.Statuses.Exists(s => s.ClassId == 24000 && s.HasDieComponent)
                && own.UnitLifeEvents.Exists(e => e.UnitId == 1 && e.IsDead)
                && hero.Statuses.Single(s => s.ClassId == 25013).HpLimitTriggeredCount == 0,
                "End-of-form death was delayed, lost its view receipt, or used fatal prevention.");
            var controlState = FightBattleCheckpointSerializer.Load(beforeOwnTurn);
            controlState.Units[0].Statuses.RemoveAll(s => s.ClassId == 24300);
            var control = FightBattleExecutor.Restore(controlState, formula, new FightDamageSettlement(), catalog, items);
            FightBattleStepEvent controlOwn = null;
            for (int i = 0; i < 30 && !controlState.Finished; i++)
            {
                var step = control.Step(controlState.Sequence, controlState.Counter + 1).Event;
                if (step.ActorId == 1) { controlOwn = step; break; }
            }
            Check(controlOwn != null, "Damage comparison did not reach the same own turn.");
            long actual = -own.DamageEvents.Single(hit => hit.SourceId == 1).DamageValue;
            long baseline = -controlOwn.DamageEvents.Single(hit => hit.SourceId == 1).DamageValue;
            long percent = (boost.StatusProperties ?? boost.ResolvedProperties).Single(p => p.Id == 231).Value;
            Check(percent > 0 && actual == (long)(baseline * (10000m + percent) / 10000m),
                "Actual spectral damage did not apply the cultivated single-hit bonus and truncation: actual="
                    + actual + ", baseline=" + baseline + ", percent=" + percent);
            cases++;
        }
        foreach (int facing in new[] { 0, 1, 2, 3 })
        {
            var cp = Fixture(catalog, formula, 3, 20, 26, false, facing, true);
            var later = new FightBattleUnitState { Id = 4, Side = 2, CharacterType = 1, Wave = 1,
                X = 8, Y = 8, Hp = 1000, MaxHp = 1000, LastMaxHp = 1000, Ended = true };
            later.Turn.Id = 4; later.Turn.Hp = 1000; later.Turn.Speed = 100; later.Turn.Ended = true;
            later.Properties.Add(new FightPropertyValue { Id = formula.PropertyId("MaxHp"), Value = 1000 });
            later.Properties.Add(new FightPropertyValue { Id = formula.PropertyId("Speed"), Value = 100 });
            cp.Units.Add(later);
            cp.Waves.Add(new FightBattleWaveState { Spawned = true, UnitIds = new List<int> { 2 } });
            cp.Waves.Add(new FightBattleWaveState { UnitIds = new List<int> { 4 } });
            var runner = FightBattleExecutor.Begin(cp, formula, new FightDamageSettlement(), catalog, items);
            for (int i = 0; i < 30 && !cp.Finished; i++) runner.Step(cp.Sequence, cp.Counter + 1);
            Check(cp.Finished && !cp.Outcome.Won && cp.Units[0].Hp == 0 && later.Hp == 1000,
                "Clearing the current wave incorrectly granted the battle-victory exemption.");
            cases++;
        }
        CheckGlobalDuration(catalog, formula, items);
        Console.WriteLine("Shadow Revenge rules passed: " + cases + " fatal/immune/CD/selection/cure/expiry/victory/cold-restore cases, including the confirmed four-global-round boundary.");
    }

    static void CheckGlobalDuration(FightOfficialCombatCatalog catalog, FightDamageFormula formula,
        FightOfficialSkillItemCatalog items)
    {
        var cp = Fixture(catalog, formula, 3, 20, 26, false, 0, false);
        var hero = cp.Units[0];
        // A slow auxiliary turn lets the other roles advance the global clock before
        // this role's own turn end, isolating the independent global duration limit.
        hero.Turn.RoundType = 1;
        hero.Turn.Speed = 1;
        hero.Properties.Single(p => p.Id == formula.PropertyId("Speed")).Value = 1;
        var runner = FightBattleExecutor.Begin(cp, formula, new FightDamageSettlement(), catalog, items);
        runner.Step(cp.Sequence, cp.Counter + 1);
        var form = hero.Statuses.Single(s => s.ClassId == 24301);
        var clock = form.Components.GlobalRoundUpdate;
        Check(clock.RulesSupported && clock.StartedGlobalRound == 1 && clock.IncludeApplicationRound
            && clock.InvokeCount == 0,
            "The original global condition did not retain the round of application.");
        bool restored = false, sawFourth = false, expired = false;
        FightBattleCheckpoint copy = null;
        FightBattleExecutor resumed = null;
        for (int i = 0; i < 150 && !cp.Finished; i++)
        {
            var step = runner.Step(cp.Sequence, cp.Counter + 1).Event;
            if (resumed != null)
            {
                resumed.Step(copy.Sequence, copy.Counter + 1);
                Check(FightBattleCheckpointSerializer.Save(cp) == FightBattleCheckpointSerializer.Save(copy),
                    "Global duration or its end-of-form death changed after restoration.");
            }
            int round = FightTurnQueue.GlobalRound(cp.Units.Select(u => u.Turn));
            if (round >= 2 && !restored)
            {
                copy = FightBattleCheckpointSerializer.Load(FightBattleCheckpointSerializer.Save(cp));
                resumed = FightBattleExecutor.Restore(copy, formula, new FightDamageSettlement(), catalog, items);
                Check(copy.Units[0].Statuses.Single(s => s.ClassId == 24301)
                    .Components.GlobalRoundUpdate.StartedGlobalRound == 1,
                    "Cold restoration restarted the global duration clock.");
                restored = true;
            }
            if (round <= 4)
            {
                Check(hero.Hp == 1 && hero.Statuses.Any(s => s.ClassId == 24301),
                    "The form expired before its fourth inclusive global round.");
                sawFourth |= round == 4;
            }
            else
            {
                Check(round == 5 && hero.Hp == 0 && !hero.Statuses.Any(s => s.ClassId == 24301)
                    && hero.Statuses.Any(s => s.ClassId == 24000),
                    "The form survived beyond four global rounds including the application round.");
                expired = true;
                break;
            }
            Check(step.ActorId != hero.Id, "The global limit fixture reached the owner's personal turn.");
        }
        Check(restored && sawFourth && expired, "The full inclusive global duration boundary was not exercised.");
    }
}
