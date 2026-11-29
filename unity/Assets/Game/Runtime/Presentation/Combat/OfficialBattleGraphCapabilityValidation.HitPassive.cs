using System;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;

namespace Zjcs.Presentation.Combat
{
    public sealed partial class OfficialBattleGraphCapabilityValidation
    {
        private static bool ValidateHitPassive => !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_HIT_PASSIVE_ITEM"));
        private int hitPassiveItem, hitPassiveStatus, hitPassiveChild, hitPassiveNativeCasts;
        private string hitPassiveMode;
        private float hitPassiveNativeClock;
        private bool hitPassiveStepObserved, hitPassiveCaptured;
        private FightBattleStatusState hitPassiveImmunity;
        private bool hitPassiveFreeze;
        private int hitPassiveFrozenTarget;

        private static OfficialBattleGraphCapabilityValidation ConfigureHitPassive(FightBattleCheckpoint checkpoint)
        {
            Require(int.TryParse(Environment.GetEnvironmentVariable("ZJCS_HIT_PASSIVE_ITEM"), out int item)
                && new[] { 10512, 10560, 10562 }.Contains(item), "Unknown hit passive fixture.");
            string mode = Environment.GetEnvironmentVariable("ZJCS_HIT_PASSIVE_MODE");
            Require(new[] { "damage", "shield", "dodge", "blinding", "immunity" }.Contains(mode),
                "Unknown hit passive result fixture.");
            // SpectralRevival excludes primary attack targets. Authored caster
            // scopes still hit it, retaining water damage for the ice secret.
            int active = mode == "immunity" ? (item == 10562 ? 10011 : 10035)
                : item == 10562 ? 10008 : 10000;
            Require(Environment.GetEnvironmentVariable("ZJCS_FIRST_PROMOTION_SKILL") == active.ToString(),
                "The fixture must use the original matching active skill.");
            var probe = ConfigureFirstPromotion(checkpoint);
            probe.hitPassiveFreeze = Environment.GetEnvironmentVariable("ZJCS_HIT_PASSIVE_FREEZE_ACCEPTANCE") == "1";
            Require(!probe.hitPassiveFreeze || item == 10560 && (mode == "damage" || mode == "shield"),
                "The original freeze diagnostic requires the water passive and a meaningful hit.");
            // Seed 1 covers the original 30% branch in both native preparation snapshots.
            // The child status probability and effect-hit calculation remain unchanged.
            if (probe.hitPassiveFreeze) checkpoint.RandomSeed = 1;
            var player = checkpoint.Units.Single(value => value.Id == 1);
            var target = checkpoint.Units.First(value => value.Side != player.Side);
            int statusId = item == 10512 ? 25005 : item == 10560 ? 25026 : 25025;
            int childId = item == 10512 ? 10850 : item == 10560 ? 11300 : 11290;
            var passive = probe.catalog.CreateStatus(statusId, player.Id, player.Id, 9925000 + statusId,
                statusId, item, 2, 20, player.SubRank,
                probe.catalog.CalculateSkillProps(statusId, 2, 20, player.SubRank)
                    .Select(pair => new FightPropertyValue { Id = pair.Key, Value = pair.Value }).ToList());
            passive.Components.HitSkill.Rate = 1f;
            player.Statuses.Add(passive);
            if (mode == "dodge" || mode == "blinding")
            {
                var unit = mode == "dodge" ? target : player;
                int id = probe.catalog.PropertyType(mode == "dodge" ? "DodgePercent" : "BlindingPercent");
                foreach (var list in new[] { unit.Properties, unit.BaseProperties }.Where(value => value != null))
                {
                    var property = list.FirstOrDefault(value => value.Id == id);
                    if (property == null) list.Add(new FightPropertyValue { Id = id, Value = 10000 });
                    else property.Value = 10000;
                }
            }
            if (mode == "immunity")
            {
                probe.hitPassiveImmunity = probe.catalog.CreateStatus(24007, target.Id, target.Id, 9924007);
                target.Statuses.Add(probe.hitPassiveImmunity);
            }
            if (mode == "shield")
            {
                var shield = probe.catalog.CreateStatus(24435, target.Id, target.Id, 9924435,
                    customShieldValue: 100000000);
                shield.ShieldInitialized = true; shield.ShieldRemainValue = 100000000;
                target.Statuses.Add(shield);
            }
            probe.hitPassiveItem = item; probe.hitPassiveStatus = statusId;
            probe.hitPassiveChild = childId; probe.hitPassiveMode = mode;
            probe.firstPromotionCaptureAfter = probe.hitPassiveFreeze ? 3f : 1.5f;
            return probe;
        }

        private void ObserveHitPassiveStep(FightBattleCheckpoint checkpoint, FightBattleStepEvent step)
        {
            if (!ValidateHitPassive) return;
            var player = checkpoint.Units.Single(value => value.Id == 1);
            var hits = step.DamageEvents.Where(value => value.SourceId == player.Id && value.SkillEntityId == skillId).ToArray();
            Require(hits.Length > 0 && (hitPassiveMode == "immunity" || hits.Length == 1),
                "The original incoming hit graph did not execute.");
            if (hitPassiveMode == "immunity")
            {
                Require(hits.Length == (hitPassiveItem == 10562 ? 3 : 1)
                    && hits.All(value => value.Immunity && value.Damage == 0),
                    "Every original scope hit must settle real immunity.");
                Require(FightBattleTargeting.Select(player, checkpoint.Units, 1,
                    skill: catalog.CreateSkill(10600, 0, 10008, 2, 20, 1, null)).Count == 0,
                    "SpectralRevival primary-selection exclusion changed.");
            }
            var hit = hits[0];
            if (hitPassiveFreeze)
            {
                var frozen = checkpoint.Units.Single(value => value.Id == hit.TargetId).Statuses
                    .Single(value => value.ClassId == 24215);
                Require(frozen.CreatorId == player.Id && frozen.ApplyingSkillItemId == 10560
                    && frozen.SourceSkillRank == 2 && frozen.SourceSkillLevel == 20 && frozen.DurationRound == 1,
                    "Original freeze lost its passive source, cultivation or one-round duration.");
                hitPassiveFrozenTarget = hit.TargetId;
            }
            Require(hitPassiveMode != "dodge" || hit.Dodge, "Expected an actual dodge.");
            Require(hitPassiveMode != "blinding" || hit.Blinding, "Expected an actual blinded attack.");
            Require(hitPassiveMode != "immunity" || hit.Immunity, "Expected actual immunity.");
            Require(hitPassiveMode != "shield" || hit.Damage == 0 && hit.ShieldDamage > 0,
                "The original hit was not absorbed by the shield.");
            bool expected = hitPassiveMode == "damage" || hitPassiveMode == "shield";
            var children = step.SkillCasts.Where(value => value.SkillEntityId == hitPassiveChild).ToArray();
            Require(children.Length == (expected ? 1 : 0), "Hit passive child dispatch differs.");
            if (expected) Require(children[0].ActorId == player.Id && children[0].SkillItemId == hitPassiveItem
                && children[0].TargetIds.Contains(hit.TargetId), "Hit passive lost its source or target.");
            if (expected) Require(step.DamageEvents.Any(value => value.SkillEntityId == hitPassiveChild
                && value.SkillItemId == hitPassiveItem && value.SourceId == player.Id && value.TargetId == hit.TargetId),
                "Hit passive child damage lost its source or target.");
            var component = player.Statuses.Single(value => value.ClassId == hitPassiveStatus).Components.HitSkill;
            Require(component.InvokeCount == children.Length, "Hit passive counter differs.");
            var saved = FightBattleCheckpointSerializer.Load(FightBattleCheckpointSerializer.Save(checkpoint));
            Require(saved.Units.Single(value => value.Id == player.Id).Statuses.Single(value => value.ClassId == hitPassiveStatus)
                .Components.HitSkill.InvokeCount == children.Length, "Hit passive checkpoint lost its counter.");
            hitPassiveStepObserved = true;
            Debug.Log("[Hit passive] Original child dispatch and checkpoint passed: " + hitPassiveItem + "/" + hitPassiveMode);
        }

        private void ObserveHitPassiveCast(FightBattleSkillCastEvent cast)
        {
            if (!ValidateHitPassive || finisherScheduled || cast.ActorId != 1 || cast.SkillEntityId != hitPassiveChild) return;
            hitPassiveNativeCasts++; hitPassiveNativeClock = Time.time;
        }

        private bool CaptureHitPassiveFrame(OfficialBattleRuntimeController controller)
        {
            if (!ValidateHitPassive || hitPassiveNativeCasts == 0 || hitPassiveCaptured
                || Time.time - hitPassiveNativeClock < .35f) return false;
            if (hitPassiveFreeze)
            {
                var target = controller.TryGetUnitTransform(hitPassiveFrozenTarget);
                var agent = target ? target.GetComponent<Zjcs.Official.BattleStatusPlayables.MyFightStatusAgent>() : null;
                bool ready = agent && agent.MyStatuses.Any(value => {
                    var entity = value ? value.GetComponent<Zjcs.Official.EntityLifecycle.MyEntity>() : null;
                    return entity && entity.Entity != null && entity.Entity.ClassId == 24215;
                });
                if (!ready)
                {
                    Require(Time.time - hitPassiveNativeClock < 2f, "The original freeze view was not bound to its actual target.");
                    return false;
                }
                System.IO.File.WriteAllText(System.IO.Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
                    "hit-passive-freeze-" + hitPassiveMode + ".json"), FightBattleCheckpointSerializer.Save(controller.Checkpoint));
                Debug.Log("[Hit passive freeze] Original 30% application, inherited source, one-round status and native graph passed: 10560/" + hitPassiveMode);
            }
            hitPassiveCaptured = true; CaptureName = "hit-passive-native"; return true;
        }

        private void ReleaseHitPassiveFixtureProtection(FightBattleCheckpoint checkpoint)
        {
            if (!ValidateHitPassive) return;
            Require(hitPassiveStepObserved, "The controlled incoming hit must be verified before the finisher.");
            // The first cast and its native frames retain the controlled result.
            // Release only this fixture's protection so the ordinary finisher can settle and leave.
            var player = checkpoint.Units.Single(value => value.Id == 1);
            var target = checkpoint.Units.First(value => value.Side != player.Side);
            if (hitPassiveMode == "dodge" || hitPassiveMode == "blinding")
            {
                var unit = hitPassiveMode == "dodge" ? target : player;
                int id = catalog.PropertyType(hitPassiveMode == "dodge" ? "DodgePercent" : "BlindingPercent");
                foreach (var list in new[] { unit.Properties, unit.BaseProperties }.Where(value => value != null))
                    foreach (var property in list.Where(value => value.Id == id)) property.Value = 0;
            }
            if (hitPassiveImmunity != null)
                Require(target.Statuses.RemoveAll(value => value.ClassId == 24007
                    && value.InstanceId == hitPassiveImmunity.InstanceId) == 1,
                    "The fixture's immunity status was lost before release.");
        }

        private void VerifyHitPassive()
        {
            if (!ValidateHitPassive) return;
            bool expected = hitPassiveMode == "damage" || hitPassiveMode == "shield";
            Require(hitPassiveStepObserved && hitPassiveNativeCasts == (expected ? 1 : 0)
                && (!expected || hitPassiveCaptured), "Hit passive native cast or captured frame differs.");
        }
    }
}
