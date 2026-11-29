using System;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Home
{
    public sealed partial class SkillDamageTestValidation
    {
        private static ShadowRevengeReceipt shadowRevenge;

        private static void PrepareAcquiredShadowRevenge(FightBattleUnitState actor)
        {
            shadowRevenge = new ShadowRevengeReceipt();
            // Only this isolated diagnostic supplies an initially injured player.
            actor.Hp = actor.Turn.Hp = 1;
        }

        private static void VerifyAcquiredShadowRevengeStep(FightBattleStepEvent step,
            FightBattleCheckpoint checkpoint, string output)
        {
            Require(checkpoint.DamageTest != null && !checkpoint.DamageTest.EnableMonsterUnlimitHp,
                "The spectral diagnostic requires finite enemy HP and real damage settlement.");
            var actor = checkpoint.Units.Single(unit => unit.Id == 1);
            var listener = actor.Statuses.Single(status => status.ClassId == 25065);
            Require(listener.HpLimitTriggeredCount <= 1, "The fatal secret fired more than once.");
            int starts = step.StatusViewEvents.Count(view => view.OwnerId == actor.Id
                && view.Status.ClassId == 24301 && view.Kind == FightBattleStatusViewEventKind.Start);
            shadowRevenge.forms += starts;
            shadowRevenge.immuneHits += step.DamageEvents.Count(hit => hit.TargetId == actor.Id
                && !hit.IsCure && hit.Immunity && hit.Damage == 0 && hit.DamageValue == 0);
            if (starts == 0 && shadowRevenge.formCheckpoint != null && step.ActorId != actor.Id
                && actor.Statuses.Any(status => status.ClassId == 24301))
            {
                Require(actor.Hp == 1 && !step.DamageEvents.Any(hit => hit.TargetId == actor.Id
                    && !hit.IsCure && hit.Damage != 0), "The live spectral holder lost HP during an enemy turn.");
                shadowRevenge.protectedSteps++;
            }
            if (starts > 0)
            {
                var form = actor.Statuses.Single(status => status.ClassId == 24301);
                var gain = actor.Statuses.Single(status => status.ClassId == 24300);
                Require(actor.Hp == 1 && listener.HpLimitTriggeredCount == 1 && !form.CanDispersed
                    && form.SourceSkillRank == listener.SourceSkillRank && form.SourceSkillLevel == 2
                    && form.SourceSubRank == actor.SubRank && gain.ApplyingSkillItemId == 10586
                    && form.ApplyingSkillItemId == 10586
                    && step.DamageEvents.Any(hit => hit.TargetId == actor.Id && !hit.IsCure
                        && hit.DamageValue < 0 && hit.AfterHp == 1),
                    "The fatal hit lost one-HP survival, cultivation or the spectral form.");
                shadowRevenge.formCheckpoint = FightBattleCheckpointSerializer.Save(checkpoint);
                VerifyShadowRevengeReplay(shadowRevenge.formCheckpoint, checkpoint.Sequence, checkpoint.Counter);
                File.WriteAllText(Path.Combine(output, "companion-shadow-revenge-form-checkpoint.json"), shadowRevenge.formCheckpoint);
                shadowRevenge.restored = true;
            }
            if (step.StatusViewEvents.Any(view => view.OwnerId == actor.Id
                && view.Status.ClassId == 24301 && view.Kind == FightBattleStatusViewEventKind.End))
            {
                Require(step.ActorId == actor.Id && actor.Hp == 0 && checkpoint.Finished && !checkpoint.Outcome.Won
                    && actor.Statuses.Any(status => status.ClassId == 24000 && status.HasDieComponent)
                    && step.UnitLifeEvents.Any(view => view.UnitId == actor.Id && view.IsDead),
                    "The unwon battle did not project direct death at the form's own-turn end.");
                Require(!string.IsNullOrEmpty(shadowRevenge.formCheckpoint), "The live form checkpoint is missing.");
                var controlState = FightBattleCheckpointSerializer.Load(shadowRevenge.formCheckpoint);
                controlState.Units.Single(unit => unit.Id == actor.Id).Statuses.RemoveAll(status => status.ClassId == 24300);
                var control = OfficialCombatAssetCatalog.LoadDefault().RestoreBattle(controlState);
                FightBattleStepEvent controlOwn = null;
                for (int i = 0; i < 64 && !controlState.Finished; i++)
                {
                    var next = control.Step(controlState.Sequence, controlState.Counter + 1).Event;
                    if (next.ActorId == actor.Id) { controlOwn = next; break; }
                }
                Require(controlOwn != null, "The damage comparison did not reach the same own turn.");
                var actual = step.DamageEvents.Where(hit => hit.SourceId == actor.Id && !hit.IsCure).ToArray();
                var baseline = controlOwn.DamageEvents.Where(hit => hit.SourceId == actor.Id && !hit.IsCure).ToArray();
                Require(actual.Length > 0 && actual.Length == baseline.Length, "The comparison changed the actual hit graph.");
                for (int i = 0; i < actual.Length; i++)
                {
                    Require(actual[i].TargetId == baseline[i].TargetId && actual[i].HitEntityId == baseline[i].HitEntityId
                        && actual[i].DamageValue < baseline[i].DamageValue && baseline[i].DamageValue < 0,
                        "The spectral modifier did not increase the corresponding real damage hit.");
                    shadowRevenge.comparisons++;
                }
                string saved = FightBattleCheckpointSerializer.Save(checkpoint);
                VerifyShadowRevengeReplay(saved, checkpoint.Sequence, checkpoint.Counter);
                File.WriteAllText(Path.Combine(output, "companion-shadow-revenge-death-checkpoint.json"), saved);
                shadowRevenge.forcedDeath = true;
            }
            File.WriteAllText(Path.Combine(output, "companion-shadow-revenge-receipt.json"), JsonUtility.ToJson(shadowRevenge, true));
        }

        private static void VerifyShadowRevengeReplay(string saved, int sequence, int counter)
        {
            var restored = FightBattleCheckpointSerializer.Load(saved);
            var replay = OfficialCombatAssetCatalog.LoadDefault().RestoreBattle(restored);
            Require(replay.Step(sequence, counter).Replayed && FightBattleCheckpointSerializer.Save(restored) == saved,
                "Restoring the secret repeated fatal survival, damage or direct death.");
        }

        private static void CompleteAcquiredShadowRevenge(bool captured, string output)
        {
            shadowRevenge.captured = captured;
            Require(captured && shadowRevenge.forms == 1 && (shadowRevenge.immuneHits > 0 || shadowRevenge.protectedSteps > 0)
                && shadowRevenge.comparisons > 0 && shadowRevenge.forcedDeath && shadowRevenge.restored,
                "The actual secret did not render and verify survival, immunity, damage, death and restoration.");
            File.WriteAllText(Path.Combine(output, "companion-shadow-revenge-receipt.json"), JsonUtility.ToJson(shadowRevenge, true));
            Debug.Log("[Acquired passive combat] 10586 fatal survival, spectral immunity, cultivated damage, direct death and restore passed.");
        }

        [Serializable]
        private sealed class ShadowRevengeReceipt
        {
            public int forms, immuneHits, protectedSteps, comparisons;
            public bool forcedDeath, restored, captured;
            [NonSerialized] public string formCheckpoint;
        }
    }
}
