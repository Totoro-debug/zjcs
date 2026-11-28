using System;
using System.Collections.Generic;

namespace Zjcs.Combat.Official
{
    internal sealed class FightBattleExistingStatusTrigger
    {
        public int Count;
        public bool OnlySelf;
        public bool PreserveCount;
        public bool HasFilter;
        public List<int> StatusIds = new List<int>();
        public List<FightGameplayTagClause> Tags = new List<FightGameplayTagClause>();

        public bool Matches(FightBattleStatusState status, FightOfficialCombatCatalog catalog)
        {
            // DamageTriggerExistStateCfg explicitly joins IDs and the filter with OR.
            if (StatusIds.Contains(status.ClassId)) return true;
            if (!HasFilter || !catalog.TryGetEntityGameplayTags(status.ClassId, out var tags)) return false;
            foreach (var clause in Tags) if (!clause.Matches(tags)) return false;
            return true;
        }
    }

    public sealed partial class FightOfficialCombatCatalog
    {
        internal bool TryReadExistingStatusTrigger(int damageId, out FightBattleExistingStatusTrigger result)
        {
            result = null;
            if (!entities.TryGetValue(damageId, out var entity)) return false;
            var damage = Component(entity, "FightDamageComponent");
            var source = damage == null ? null : Component(damage, "TriggerExistStateCfg");
            if (source == null || Int(source, "TriggerCount") == 0) return false;
            var definition = new FightBattleExistingStatusTrigger {
                Count = Int(source, "TriggerCount"),
                OnlySelf = Bool(source, "IsOnlyTriggerStatusApplyBySelf"),
                PreserveCount = Bool(source, "ActiveTriggerNotComsumeRound")
            };
            if (definition.Count < -1) throw new NotSupportedException("Unsupported active status trigger count.");
            definition.StatusIds.AddRange(IntArray(source, "StatusIds"));
            var filter = Component(source, "FilterCondition");
            definition.HasFilter = filter != null;
            if (!ReadSourceSkillTagFilter(filter, definition.Tags))
                throw new NotSupportedException("Unsupported active status trigger filter.");
            if (definition.StatusIds.Count == 0 && !definition.HasFilter) return false;
            result = definition;
            return true;
        }
    }

    public sealed partial class FightBattleExecutor
    {
        private void ApplyExistingStatusTriggers(FightBattleUnitState actor, FightBattleUnitState target,
            FightBattleHitDefinition hit, float hitDelay)
        {
            var context = movementStartContext;
            if (statusCatalog == null || context == null || actor == null || target == null
                || !target.IsAlive || hit == null
                || !statusCatalog.TryReadExistingStatusTrigger(hit.DamageId, out var trigger)) return;
            float previousTime = context.StatusStartTime;
            context.StatusStartTime = Math.Max(previousTime, hitDelay);
            try
            {
                foreach (var status in new List<FightBattleStatusState>(target.Statuses))
                {
                    if (status == null || !target.IsAlive || !target.Statuses.Contains(status)
                        || status.ForbiddenType != 0 || status.StackCount <= 0
                        || !status.HasRoundStartTrigger || !status.RoundStartRulesSupported
                        || trigger.OnlySelf && status.CreatorId != actor.Id
                        || !trigger.Matches(status, statusCatalog)) continue;
                    int remaining = FightStatusLifecycle.RoundStartRemainingCount(status);
                    if (trigger.Count == -1 && remaining < 0)
                        throw new NotSupportedException("An unlimited status cannot exhaust all remaining invocations.");
                    int count = trigger.Count == -1 ? remaining
                        : remaining < 0 ? trigger.Count : Math.Min(trigger.Count, remaining);
                    int listenerId = FightStatusLifecycle.ResolveTargetUnitId(status,
                        status.RoundStartListenTarget, units);
                    if (!unitById.TryGetValue(listenerId, out var listener)) continue;
                    bool consume = !(trigger.PreserveCount && trigger.Count > 0);
                    for (int index = 0; index < count && target.IsAlive && target.Statuses.Contains(status); index++)
                        ExecuteRoundStartStatus(target, listener, status, false,
                            status.RoundStartPhase, consumeCount: consume);
                }
            }
            finally { context.StatusStartTime = previousTime; }
        }
    }
}
