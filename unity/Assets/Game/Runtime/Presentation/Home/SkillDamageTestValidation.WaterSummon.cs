using System;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Home
{
    public sealed partial class SkillDamageTestValidation
    {
        private sealed class AcquiredWaterSummon
        {
            [Serializable] private sealed class Receipt
            {
                public int summons, singleCures, areaCures, hpRestorations;
                public bool restored, expired, modelCaptured, singleCaptured, areaCaptured;
            }
            private readonly Receipt receipt = new Receipt();
            private readonly string output;
            private int summonId;
            internal AcquiredWaterSummon(string output) { this.output = output; }
            internal bool NeedsSingleCapture => receipt.singleCures > 0 && !receipt.singleCaptured;
            internal bool NeedsAreaCapture => receipt.areaCures > 0 && !receipt.areaCaptured;
            internal void CapturedSingle() { receipt.singleCaptured = true; }
            internal void CapturedArea() { receipt.areaCaptured = true; }

            internal void Prepare(FightBattleCheckpoint checkpoint)
            {
                // Only the isolated diagnostic starts injured to exercise real healing.
                var actor = checkpoint.Units.Single(u => u.Id == 1);
                actor.Hp = actor.Turn.Hp = Math.Max(1L, actor.MaxHp / 4);
                // Observe one complete authored lifetime without a later summon.
                actor.Skills.Single(s => s.Slot == 0).LimitedTimes = 1;
                actor.SkillState.Slots.Single(s => s.Slot == 0).LimitedTimes = 1;
                checkpoint.MaxRound = 20;
                if (checkpoint.IsPlayerRoundLimit) checkpoint.PlayerRoundLimit = 20;
            }

            internal int Observe(FightBattleStepEvent step, FightBattleCheckpoint checkpoint)
            {
                foreach (var cast in step.SkillCasts.Where(c => c.ActorId == 1 && c.SkillItemId == 10071))
                {
                    var spawn = cast.HitSelections.Single(h => h.HitEntityId == 10841).SpawnedUnits.Single();
                    var summon = checkpoint.Units.Single(u => u.Id == spawn.UnitId);
                    var actor = checkpoint.Units.Single(u => u.Id == 1);
                    var skill = actor.Skills.Single(s => s.Slot == 0);
                    Require(summonId == 0 && cast.SkillEntityId == 10840 && summon.MonsterId == 3184
                        && summon.MasterId == actor.Id && summon.Level == skill.Level
                        && Math.Abs(spawn.Delay - .6f) < .0001f
                        && Math.Abs(spawn.X - actor.X) + Math.Abs(spawn.Y - actor.Y) == 2
                        && summon.Skills.OrderBy(s => s.Slot).Select(s => s.EntityId).SequenceEqual(new[] { 16250, 16260 })
                        && summon.Statuses.Any(s => s.ClassId == 10842 && s.DurationRound == 5 && !s.CanDispersed)
                        && summon.Statuses.Any(s => s.ClassId == 24008),
                        "Water Spirit lost its original identity, slots, timing, stealth or five-turn lifespan.");
                    var catalog = OfficialCombatAssetCatalog.LoadDefault().Load();
                    var inherited = catalog.CalculateSummonInheritance(3184, skill.Level, skill.Rank,
                        actor.SubRank, actor.Properties.ToDictionary(p => p.Id, p => p.Value));
                    var standard = catalog.CalculateMonsterProps(3184, 0, skill.Level, actor.SubRank);
                    foreach (int id in new[] { 1, 2, 3, 4 })
                    {
                        long expected = (standard.TryGetValue(id, out long normal) ? normal : 0)
                            + (inherited.Fixed.TryGetValue(id, out long fixedValue) ? fixedValue : 0)
                            + (inherited.Summoner.TryGetValue(id, out long added) ? added : 0);
                        Require(summon.BaseProperties.Where(p => p.Id == id).Sum(p => p.Value) == expected,
                            "The cultivated Water Spirit lost its current official inheritance.");
                    }
                    summonId = summon.Id; receipt.summons++;
                    VerifyRestore(checkpoint);
                }
                int cures = 0;
                foreach (var hit in step.DamageEvents.Where(h => h.SourceId == summonId && h.IsCure))
                {
                    bool single = hit.SkillEntityId == 16250;
                    Require((single || hit.SkillEntityId == 16260)
                        && hit.HitEntityId == (single ? 16251 : 16261)
                        && hit.DamageEntityId == (single ? 16252 : 16262)
                        && hit.DamageValue >= 0 && hit.AfterHp >= hit.BeforeHp && hit.AfterHp <= hit.MaxHp,
                        "Water Spirit lost its original healing child or HP settlement.");
                    if (single) receipt.singleCures++; else receipt.areaCures++;
                    if (hit.AfterHp > hit.BeforeHp) receipt.hpRestorations++;
                    cures++;
                }
                if (receipt.singleCures > 0 && receipt.areaCures == 0)
                {
                    // Both authored skills have zero cooldown. The confirmed slot
                    // order therefore always selects the first. After observing it,
                    // this isolated diagnostic makes that slot unavailable so the
                    // original second skill and its native animation are tested too.
                    var summon = checkpoint.Units.Single(u => u.Id == summonId);
                    summon.Skills.RemoveAll(s => s.Slot == 0);
                    summon.SkillState.Slots.RemoveAll(s => s.Slot == 0);
                    summon.Hp = summon.Turn.Hp = Math.Max(1L, summon.MaxHp / 4);
                }
                if (summonId > 0 && !checkpoint.Units.Single(u => u.Id == summonId).IsAlive && !receipt.expired)
                {
                    Require(!checkpoint.Units.Single(u => u.Id == summonId).Statuses.Any(s => s.ClassId == 10842),
                        "The expired Water Spirit retained its lifetime status.");
                    receipt.expired = true;
                    VerifyRestore(checkpoint);
                }
                return cures;
            }

            private void VerifyRestore(FightBattleCheckpoint checkpoint)
            {
                string saved = FightBattleCheckpointSerializer.Save(checkpoint);
                var cold = FightBattleCheckpointSerializer.Load(saved);
                Require(OfficialCombatAssetCatalog.LoadDefault().RestoreBattle(cold)
                    .Step(cold.Sequence, cold.Counter).Replayed
                    && FightBattleCheckpointSerializer.Save(cold) == saved,
                    "Restoring Water Spirit repeated its summon, healing or expiry.");
                receipt.restored = true;
                File.WriteAllText(Path.Combine(output, "acquired-water-summon-checkpoint.json"), saved);
            }

            internal bool IsVisible() => summonId > 0
                && FindObjectsOfType<BattleNativeMonsterRenderer>().Any(model =>
                    model.name == "MonsterModel_3184" && model.EntityRoot.name == "BattleUnit_" + summonId
                    && model.TryGetComponent<MeshRenderer>(out var renderer) && renderer.enabled
                    && model.TryGetComponent<MeshFilter>(out var filter) && filter.sharedMesh
                    && filter.sharedMesh.vertexCount > 0);

            internal void Complete(bool captured)
            {
                receipt.modelCaptured = captured;
                File.WriteAllText(Path.Combine(output, "acquired-water-summon-receipt.json"), JsonUtility.ToJson(receipt, true));
                Require(receipt.summons == 1 && receipt.singleCures > 0 && receipt.areaCures > 0
                    && receipt.hpRestorations > 0 && receipt.expired && receipt.restored
                    && captured && receipt.singleCaptured && receipt.areaCaptured,
                    "Water Spirit did not render its model and both heals, restore HP, expire and restore.");
                Debug.Log("[Acquired active combat] 10071 cultivated summon, both healing skills, native model, lifespan and restore passed.");
            }
        }
    }
}
