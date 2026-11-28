using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Home
{
    public sealed partial class SkillDamageTestValidation
    {
        private sealed class AcquiredFinalShadow
        {
            [Serializable] private sealed class Receipt
            {
                public int casts, mainHits, forcedTicks;
                public bool restored, captured, childCaptured;
            }
            private readonly Receipt receipt = new Receipt();
            private readonly Dictionary<int, int> remaining = new Dictionary<int, int>();
            private readonly string output;
            private float maximumDeltaTime;
            internal AcquiredFinalShadow(string output) { this.output = output; }
            internal bool NeedsChildCapture => receipt.forcedTicks > 0 && !receipt.childCaptured;
            internal void CapturedChild() { receipt.childCaptured = true; }

            internal void Prepare(FightBattleCheckpoint checkpoint)
            {
                var actor = checkpoint.Units.Single(u => u.Id == 1);
                var active = actor.Skills.Single(s => s.ItemId == 10078 && s.Slot == 0);
                var catalog = OfficialCombatAssetCatalog.LoadDefault().Load();
                // Only this isolated diagnostic supplies pre-existing erosion. The tested
                // skill is obtained, equipped and cultivated through the normal skill page.
                foreach (var target in checkpoint.Units.Where(u => u.Side != actor.Side && u.IsAlive))
                {
                    var status = catalog.CreateStatus(24474, target.Id, actor.Id, 478000 + target.Id,
                        11390, 10064, active.Rank, active.Level, actor.SubRank, actor.Properties);
                    target.Statuses.Add(status);
                    remaining[target.Id] = FightStatusLifecycle.RoundStartRemainingCount(status);
                }
                // Start this isolated encounter with its initial cooldown already
                // elapsed, so the authored three-turn erosion is still present.
                var slot = actor.SkillState.Slots.Single(s => s.Slot == 0);
                slot.LastRound = -(int)slot.Cooldown;
                slot.HasInitializedLastRound = true;
                maximumDeltaTime = Time.maximumDeltaTime;
                Time.maximumDeltaTime = Mathf.Min(maximumDeltaTime, 1f / 60f);
            }

            internal void Observe(FightBattleStepEvent step, FightBattleCheckpoint checkpoint)
            {
                foreach (var cast in step.SkillCasts.Where(c => c.ActorId == 1 && c.Slot == 0 && c.SkillItemId == 10078))
                {
                    var main = step.DamageEvents.Single(h => cast.DamageEventIds.Contains(h.DamageId));
                    Require(cast.SkillEntityId == 11750 && main.SourceId == 1 && main.TargetId != 1
                        && main.HitEntityId == 11751 && main.DamageEntityId == 11752
                        && main.DamageType == 1 && main.ElementType == 104 && !main.TrueDamage
                        && !main.IsCure && main.Damage < 0,
                        "Final Shadow lost its cultivated ordinary dark main hit.");
                    var children = step.SkillCasts.Where(c => c.SkillEntityId == 12560 && c.SkillItemId == 10064).ToArray();
                    File.WriteAllText(Path.Combine(output, "acquired-final-shadow-latest.json"),
                        FightBattleCheckpointSerializer.Save(checkpoint));
                    Require(remaining.TryGetValue(main.TargetId, out int expected)
                        && (expected > 0 || receipt.forcedTicks > 0) && children.Length == expected,
                        "Final Shadow did not immediately trigger every pre-existing remaining erosion tick: target="
                        + main.TargetId + ", expected=" + expected + ", actual=" + children.Length);
                    foreach (var child in children)
                    {
                        var hit = step.DamageEvents.Single(h => child.DamageEventIds.Contains(h.DamageId));
                        Require(child.ActorId == 1 && child.Slot < 0 && hit.SourceId == 1
                            && hit.TargetId == main.TargetId && hit.HitEntityId == 12561
                            && hit.DamageEntityId == 10027 && hit.DamageType == 1 && hit.ElementType == 104
                            && !hit.TrueDamage && !hit.IsCure && hit.Damage < 0
                            && step.DamageEvents.IndexOf(hit) > step.DamageEvents.IndexOf(main),
                            "Forced erosion lost its original source, child, dark damage or main-hit ordering.");
                    }
                    Require(!checkpoint.Units.Single(u => u.Id == main.TargetId).Statuses.Any(s => s.ClassId == 24474),
                        "Final Shadow retained an exhausted erosion status.");
                    receipt.casts++; receipt.mainHits++; receipt.forcedTicks += children.Length;
                    string saved = FightBattleCheckpointSerializer.Save(checkpoint);
                    var restored = FightBattleCheckpointSerializer.Load(saved);
                    var replay = OfficialCombatAssetCatalog.LoadDefault().RestoreBattle(restored);
                    Require(replay.Step(restored.Sequence, restored.Counter).Replayed
                        && FightBattleCheckpointSerializer.Save(restored) == saved,
                        "Final Shadow repeated a forced tick or status expiry after restoration.");
                    receipt.restored = true;
                    File.WriteAllText(Path.Combine(output, "acquired-final-shadow-checkpoint.json"), saved);
                }
                foreach (var target in checkpoint.Units.Where(u => remaining.ContainsKey(u.Id)))
                    remaining[target.Id] = target.Statuses.Where(s => s.ClassId == 24474)
                        .Sum(FightStatusLifecycle.RoundStartRemainingCount);
            }

            internal void Complete(bool captured)
            {
                Time.maximumDeltaTime = maximumDeltaTime;
                receipt.captured = captured;
                Require(receipt.casts > 0 && receipt.mainHits > 0 && receipt.forcedTicks > 0
                    && receipt.restored && captured && receipt.childCaptured,
                    "Final Shadow did not render its actual main hit and forced erosion child, exhaust the status and restore.");
                File.WriteAllText(Path.Combine(output, "acquired-final-shadow-receipt.json"), JsonUtility.ToJson(receipt, true));
                Debug.Log("[Acquired active combat] 10078 cultivated dark main hit, all remaining erosion, original child, expiry and restore passed.");
            }
        }
    }
}
