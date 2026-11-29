using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class SkillDamageTestValidation
    {
        private sealed class AcquiredFrenzyTotem
        {
            [Serializable] private sealed class Receipt
            {
                public int summons, actions, auras, advances;
                public bool expired, restored, modelCaptured, auraCaptured, actionCaptured;
            }
            private readonly Receipt receipt = new Receipt();
            private readonly string output;
            private Dictionary<int, long> previousNext = new Dictionary<int, long>();
            private int summonId;
            internal AcquiredFrenzyTotem(string output) { this.output = output; }
            internal bool NeedsAuraCapture => receipt.auras > 0 && !receipt.auraCaptured;
            internal bool NeedsActionCapture => receipt.actions > 0 && !receipt.actionCaptured;
            internal void CapturedAura() { receipt.auraCaptured = true; }
            internal void CapturedAction() { receipt.actionCaptured = true; }
            internal void Prepare(FightBattleCheckpoint checkpoint)
            {
                var actor = checkpoint.Units.Single(u => u.Id == 1);
                actor.Skills.Single(s => s.Slot == 0).LimitedTimes = 1;
                actor.SkillState.Slots.Single(s => s.Slot == 0).LimitedTimes = 1;
                checkpoint.MaxRound = 30;
                if (checkpoint.IsPlayerRoundLimit) checkpoint.PlayerRoundLimit = 30;
                previousNext = checkpoint.Timeline.Entries.ToDictionary(e => e.Id, e => e.Next);
            }
            internal int Observe(FightBattleStepEvent step, FightBattleCheckpoint checkpoint)
            {
                foreach (var cast in step.SkillCasts.Where(c => c.ActorId == 1 && c.SkillItemId == 10080))
                {
                    var spawn = cast.HitSelections.SelectMany(h => h.SpawnedUnits).Single();
                    var summon = checkpoint.Units.Single(u => u.Id == spawn.UnitId);
                    var actor = checkpoint.Units.Single(u => u.Id == 1);
                    var skill = actor.Skills.Single(s => s.Slot == 0);
                    Require(summonId == 0 && cast.SkillEntityId == 12060 && summon.MonsterId == 3190
                        && summon.MasterId == actor.Id && summon.Level == skill.Level
                        && Math.Abs(spawn.Delay - .65f) < .0001f
                        && Math.Abs(spawn.X - actor.X) + Math.Abs(spawn.Y - actor.Y) <= 4
                        && summon.Skills.Count == 1 && summon.Skills[0].EntityId == 56790
                        && summon.Statuses.Any(s => s.ClassId == 12062 && s.DurationRound == 5 && !s.CanDispersed)
                        && summon.Statuses.Any(s => s.ClassId == 24008)
                        && summon.Statuses.Any(s => s.ClassId == 25107),
                        "Frenzy Totem lost its original summon, action, stealth, range aura or five-turn lifespan.");
                    var catalog = Zjcs.Presentation.Combat.OfficialCombatAssetCatalog.LoadDefault().Load();
                    var inherited = catalog.CalculateSummonInheritance(3190, skill.Level, skill.Rank,
                        actor.SubRank, actor.BaseProperties.ToDictionary(p => p.Id, p => p.Value));
                    var standard = catalog.CalculateMonsterProps(3190, 0, skill.Level, actor.SubRank);
                    foreach (int id in new[] { 1, 2, 3, 4 })
                    {
                        long expected = (standard.TryGetValue(id, out long normal) ? normal : 0)
                            + (inherited.Fixed.TryGetValue(id, out long fixedValue) ? fixedValue : 0)
                            + (inherited.Summoner.TryGetValue(id, out long added) ? added : 0);
                        Require(summon.BaseProperties.Where(p => p.Id == id).Sum(p => p.Value) == expected,
                            "The cultivated totem lost its current official inheritance.");
                    }
                    summonId = summon.Id; receipt.summons++;
                    VerifyRestore(checkpoint);
                }
                int actions = step.SkillCasts.Count(c => c.ActorId == summonId && c.SkillEntityId == 56790);
                receipt.actions += actions;
                foreach (var view in step.StatusViewEvents.Where(v => v.Kind == FightBattleStatusViewEventKind.Start
                    && v.Status.CreatorId == summonId))
                {
                    if (view.Status.ClassId == 24193) receipt.auras++;
                    if (view.Status.ClassId != 24387) continue;
                    var owner = checkpoint.Units.Single(u => u.Id == view.OwnerId);
                    var status = owner.Statuses.SingleOrDefault(s => s.InstanceId == view.Status.InstanceId);
                    Require(status == null || status.Components.RoundInterval.TriggeredCount == 1,
                        "Inspiration did not advance its recipient once during application.");
                    long baseline = owner.Id == step.ActorId
                        ? checkpoint.Timeline.Current + owner.Turn.IntervalTicks : previousNext[owner.Id];
                    long delta = (long)Math.Round((double).2f * owner.Turn.IntervalTicks, MidpointRounding.AwayFromZero);
                    WriteDiagnostic(checkpoint, IsVisible());
                    Require(checkpoint.Timeline.Entries.Single(e => e.Id == owner.Id).Next
                        == baseline - delta,
                        "The real totem did not immediately advance its recipient's next action by 20 percent.");
                    if (receipt.advances == 0) VerifyRestore(checkpoint);
                    receipt.advances++;
                }
                if (summonId > 0 && !checkpoint.Units.Single(u => u.Id == summonId).IsAlive && !receipt.expired)
                {
                    Require(checkpoint.Units.All(u => !u.Statuses.Any(s => s.ClassId == 24193 && s.CreatorId == summonId)),
                        "The expired totem left its range aura on a recipient.");
                    receipt.expired = true;
                    VerifyRestore(checkpoint);
                }
                previousNext = checkpoint.Timeline.Entries.ToDictionary(e => e.Id, e => e.Next);
                return actions;
            }
            private void VerifyRestore(FightBattleCheckpoint checkpoint)
            {
                string saved = FightBattleCheckpointSerializer.Save(checkpoint);
                var cold = FightBattleCheckpointSerializer.Load(saved);
                Require(Zjcs.Presentation.Combat.OfficialCombatAssetCatalog.LoadDefault().RestoreBattle(cold)
                    .Step(cold.Sequence, cold.Counter).Replayed && FightBattleCheckpointSerializer.Save(cold) == saved,
                    "Restoring the totem repeated its summon, action advance or aura expiry.");
                receipt.restored = true;
                File.WriteAllText(Path.Combine(output, "acquired-frenzy-totem-checkpoint.json"), saved);
            }
            internal bool IsVisible() => summonId > 0
                && FindObjectsOfType<BattleNativeMonsterRenderer>().Any(model =>
                    model.name == "MonsterModel_3190" && model.EntityRoot.name == "BattleUnit_" + summonId
                    && model.TryGetComponent<MeshRenderer>(out var renderer) && renderer.enabled
                    && model.TryGetComponent<MeshFilter>(out var filter) && filter.sharedMesh
                    && filter.sharedMesh.vertexCount > 0);
            internal void WriteDiagnostic(FightBattleCheckpoint checkpoint, bool captured)
            {
                receipt.modelCaptured = captured;
                File.WriteAllText(Path.Combine(output, "acquired-frenzy-totem-diagnostic.json"),
                    FightBattleCheckpointSerializer.Save(checkpoint));
                File.WriteAllText(Path.Combine(output, "acquired-frenzy-totem-receipt.json"),
                    JsonUtility.ToJson(receipt, true));
            }
            internal void Complete(bool captured)
            {
                receipt.modelCaptured = captured;
                Require(receipt.summons == 1 && receipt.actions > 0 && receipt.auras > 0 && receipt.advances > 0
                    && receipt.expired && receipt.restored && captured && receipt.auraCaptured && receipt.actionCaptured,
                    "Frenzy Totem did not render its model, aura and action, advance a recipient, expire and restore.");
                File.WriteAllText(Path.Combine(output, "acquired-frenzy-totem-receipt.json"), JsonUtility.ToJson(receipt, true));
                Debug.Log("[Acquired active combat] 10080 cultivated summon, aura, immediate 20-percent advance, native model, lifespan and restore passed.");
            }
        }
    }
}
