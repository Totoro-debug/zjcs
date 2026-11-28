using System;

namespace Zjcs.Combat.Official
{
    public sealed partial class FightBattleExecutor
    {
        public FightBattleExecutionResult Step(int sequence, int counter)
        {
            foreach (var unit in StatusOwners())
                if (unit.StatusStarted != null || unit.StatusEnded != null || unit.StatusRefreshed != null || unit.StatusForbiddenChanged != null
                    || unit.HpUpdated != null || unit.HpIncreased != null || unit.HpDecreased != null || unit.StatusRoundResolver != null
                    || unit.RoundStartClockResolver != null || unit.StatusApplicationRejected != null
                    || unit.CooldownActionTriggered != null)
                    throw new InvalidOperationException("A battle unit is already executing a step.");
            if (sequence != checkpoint.Sequence) throw new InvalidOperationException("Fight sequence does not match.");
            if (counter <= checkpoint.Counter)
            {
                FightBattleStepReceipt receipt = Receipt(sequence, counter);
                if (receipt == null) throw new InvalidOperationException("Fight step counter is stale.");
                return new FightBattleExecutionResult
                {
                    Checkpoint = checkpoint,
                    Event = FightBattleCheckpointSerializer.CopyStepEvent(receipt.Event),
                    Replayed = true
                };
            }
            if (counter != checkpoint.Counter + 1) throw new InvalidOperationException("Fight step counter is out of order.");
            if (checkpoint.Finished) throw new InvalidOperationException("Fight is already finished.");

            bool mutexChanged = false;
            foreach (var unit in StatusOwners())
            {
                foreach (var status in unit.Statuses) RestoreStackCountDefinition(status);
                mutexChanged |= SynchronizeDeathForbidden(unit);
                mutexChanged |= statusMutex.Synchronize(unit);
            }
            if (mutexChanged && statusCatalog != null)
                FightStatusPropertyRuntime.RebuildAll(units, statusCatalog, formula);
            foreach (var unit in StatusOwners())
            {
                unit.StatusStarted = OnStatusStarted;
                unit.StatusApplied = ApplyTargetStatusReactions;
                unit.StatusApplicationRejected = template => RejectStatusApplication(unit, template);
                unit.StatusEnded = OnStatusEnded;
                unit.StatusRefreshed = OnStatusViewRefreshed;
                unit.CooldownActionTriggered = OnCooldownActionTriggered;
                unit.HpUpdated = OnHpUpdated;
                unit.HpIncreased = OnHpIncreased;
                unit.HpDecreased = OnNonHitHpDecreased;
                unit.StatusForbiddenChanged = OnStatusForbiddenChanged;
                unit.StatusRoundResolver = StatusClockRound;
                unit.RoundStartClockResolver = RoundStartClockRound;
                foreach (var status in unit.Statuses) status.StackChanged = OnStatusStackChanged;
            }
            try
            {
                BeginGridViewEvents();
                BeginStatusViewEvents();
                BeginUnitEndEvents();
                BeginUnitLifeEvents();
                BeginStatusActionEvents();
                BeginStatusSecondsHits();
                CleanupGridItems();
                if (statusCatalog != null)
                    foreach (var source in new System.Collections.Generic.List<FightBattleUnitState>(units))
                        if (source.Statuses.Exists(status => status != null && status.HasMoveRange
                            && status.MoveRangeHandleType == 1))
                            FightStatusTriggerRuntime.ApplyMoveRange(source, units, statusCatalog, random, false);
                var result = StepCore(sequence, counter);
                CompleteStatusViewEvents(result.Event);
                CompleteUnitEndEvents(result.Event);
                CompleteUnitLifeEvents(result.Event);
                CompleteStatusActionEvents(result.Event);
                CompleteStatusSecondsHits();
                return result;
            }
            finally
            {
                ClearGridViewEvents();
                ClearStatusViewEvents();
                unitEndEvents = null;
                ClearUnitLifeEvents();
                statusActionEvents = null;
                ClearStatusSecondsHits();
                // Include units summoned during this step. No delegate or executor is retained
                // by the checkpoint, including when a configuration fails during a nested cast.
                foreach (var unit in StatusOwners(true))
                {
                    unit.StatusStarted = null;
                    unit.StatusApplied = null;
                    unit.StatusApplicationRejected = null;
                    unit.StatusEnded = null;
                    unit.StatusRefreshed = null;
                    unit.CooldownActionTriggered = null;
                    unit.HpUpdated = null;
                    unit.HpIncreased = null;
                    unit.HpDecreased = null;
                    unit.StatusForbiddenChanged = null;
                    unit.StatusRoundResolver = null;
                    unit.RoundStartClockResolver = null;
                    foreach (var status in unit.Statuses) status.StackChanged = null;
                }
                movementStartContext = null;
                roundStartNotForbiddenListener = null;
            }
        }

        private void OnStatusEnded(FightBattleUnitState owner, FightBattleStatusState ended)
        {
            RecordUnitEnd(owner, ended);
            RecordGridStatus(owner, ended, FightBattleGridViewEventKind.StatusEnd);
            RecordStatusView(owner, ended, FightBattleStatusViewEventKind.End);
            if (ended != null) ended.StackChanged = null;
            statusMutex.Remove(owner, ended);
            FightStatusTriggerRuntime.RemoveMoveRangeChildren(owner, ended, units);
            if (owner != null && owner.Ended)
                foreach (var remaining in new System.Collections.Generic.List<FightBattleStatusState>(owner.Statuses))
                    FightStatusTriggerRuntime.RemoveMoveRangeChildren(owner, remaining, units);
            if (statusCatalog != null && ended != null && ended.HasPropertyComponent)
                FightStatusPropertyRuntime.RebuildAll(units, statusCatalog, formula);
            RefreshShieldAttackPresence(owner, ended);
            ExecuteOwnStatusEndActions(owner, ended);
            ExecuteStatusEndReactions(owner, ended);
            if (movementStartContext != null && statusCatalog != null && owner != null && ended != null
                && FightStatusLifecycle.AllowsEndAction(ended))
            {
                var logicInvocations = FightStatusLogicRuntime.Apply(owner, ended,
                    FightStatusLogicEvent.StatusEnd, owner, owner, null, null, units,
                    statusCatalog, random, nextStatusInstanceId: NextStatusInstanceId);
                if (logicInvocations.Count > 0)
                {
                    float logicDelay = 0f;
                    ExecuteConfiguredStatusSkills(logicInvocations, movementStartContext.Casts,
                        movementStartContext.DamageEvents, movementStartContext.Movements,
                        ref logicDelay, out float logicDuration, out float logicActionDuration);
                    movementStartContext.Duration = Math.Max(movementStartContext.Duration,
                        Math.Max(logicDelay, logicDuration));
                    movementStartContext.ActionDuration = Math.Max(movementStartContext.ActionDuration,
                        logicActionDuration);
                }
            }
            if (movementStartContext == null || statusCatalog == null || owner == null
                || owner.Ended || ended == null || ended.ActionType != 70) return;
            foreach (var listener in new System.Collections.Generic.List<FightBattleStatusState>(owner.Statuses))
            {
                if (listener == null || !listener.HasHpLessThan
                    || !listener.HpLessThanCheckExistForbidden || !owner.Statuses.Contains(listener)) continue;
                FightStatusTriggerRuntime.Apply(owner, statusCatalog, false, random: random,
                    units: units, startingStatus: listener, executeHpSkills: ExecuteHpStartupSkills);
            }
        }

        private void OnStatusStarted(FightBattleUnitState owner, FightBattleStatusState status)
        {
            StartShieldConversion(owner, status);
            if (status != null) status.StackChanged = OnStatusStackChanged;
            FightStatusTriggerRuntime.InitializeRepeatableHpCrossing(owner, status);
            InitializeStatusDeathForbidden(owner, status);
            statusMutex.Add(owner, status);
            if (statusCatalog != null && status != null
                && (status.HasPropertyComponent || status.ShieldKind != FightBattleShieldKind.None))
                FightStatusPropertyRuntime.RebuildAll(units, statusCatalog, formula);
            // FightStatusComponentImplement.Start initializes the status round clock before
            // publishing its start notification. Capture the same initialized state so the
            // first native view receives the final round/shield snapshot without a synthetic
            // follow-up update in the same step.
            if (status != null) FightStatusLifecycle.Initialize(status, StatusClockRound(status));
            RecordGridStatus(owner, status, FightBattleGridViewEventKind.StatusStart);
            RecordStatusView(owner, status, FightBattleStatusViewEventKind.Start);
            StartConfiguredDeathStatus(owner, status);
            RefreshShieldAttackPresence(owner, status);
            var context = movementStartContext;
            if (context == null || statusCatalog == null || status == null
                || owner == null || owner.Ended) return;

            // FightStatusComponentImplement.Start initializes props, registers the status,
            // initializes its round clock, then fires status start. Stacking/discarding an
            // existing entity does not enter this callback.
            InitializeRoundStartDelay(status);
            var logicInvocations = new System.Collections.Generic.List<FightBattleStatusSkillInvocation>();
            if (!status.LogicSelfInitialized)
            {
                logicInvocations.AddRange(FightStatusLogicRuntime.Apply(owner, status,
                    FightStatusLogicEvent.StatusSelfInit, owner, owner, null, null, units,
                    statusCatalog, random, nextStatusInstanceId: NextStatusInstanceId));
                status.LogicSelfInitialized = true;
            }
            logicInvocations.AddRange(FightStatusLogicRuntime.Apply(owner, status,
                FightStatusLogicEvent.StatusStart, owner, owner, null, null, units,
                statusCatalog, random, nextStatusInstanceId: NextStatusInstanceId));
            if (logicInvocations.Count > 0)
            {
                float logicDelay = Math.Max(0f, context.StatusStartTime);
                ExecuteConfiguredStatusSkills(logicInvocations, context.Casts, context.DamageEvents,
                    context.Movements, ref logicDelay, out float logicDuration,
                    out float logicActionDuration);
                context.Duration = Math.Max(context.Duration, Math.Max(logicDelay, logicDuration));
                context.ActionDuration = Math.Max(context.ActionDuration, logicActionDuration);
            }
            status.LogicStartInitialized = true;
            FightStatusLifeReduction.OnApplied(owner, status);
            if (!owner.Statuses.Contains(status) || owner.Ended) return;
            ApplyMissingStatusStart(owner, status);
            StartMoveScope(owner, status);
            StartHpStatus(owner, status);
            StartRoundStatus(owner, status);
            StartGlobalRoundStatus(owner, status);
            OnStatusStackChanged(status);
            if (!status.HasMoveNear || !status.MoveNearTryAtStart || !status.MoveNearRulesSupported
                || owner.Hp <= 0 && !IsGridSkillSource(owner) || !owner.Statuses.Contains(status)) return;
            var invocations = FightStatusTriggerRuntime.CollectMoveNearSkills(owner, StatusOwners(),
                FightStatusTriggerRuntime.MoveNearEventStart, null, random, status);
            if (invocations.Count == 0) return;
            FightStatusPropertyRuntime.RebuildAll(units, statusCatalog, formula);
            foreach (var invocation in invocations)
                invocation.Delay += Math.Max(0f, context.StatusStartTime);
            float delay = 0f;
            ExecuteConfiguredStatusSkills(invocations, context.Casts, context.DamageEvents,
                context.Movements, ref delay, out float duration, out float actionDuration);
            context.Duration = Math.Max(context.Duration, Math.Max(delay, duration));
            context.ActionDuration = Math.Max(context.ActionDuration, actionDuration);
        }

        private void StartConfiguredDeathStatus(FightBattleUnitState owner, FightBattleStatusState status)
        {
            if (owner == null || status == null || !status.HasDieComponent || owner.Hp <= 0) return;
            // Original FightStatusDieComponent.Start calls SetHp(0) directly, bypassing
            // damage, shields and every fatal-damage lower-limit listener.
            owner.Hp = 0;
            owner.HpUpdated?.Invoke(owner);
            var context = movementStartContext;
            if (context == null) { SynchronizeDeathForbidden(owner); return; }
            float delay = Math.Max(0f, context.StatusStartTime), duration = 0f, actionDuration = -1f;
            ExecuteRoleDeathSkills(owner, delay, context.Casts, context.DamageEvents,
                context.Movements, ref delay, ref duration, ref actionDuration);
            if (owner.Hp <= 0)
            {
                var killer = ResolveUnit(FightBattleStatusOrigin.Resolve(status).UnitId);
                var invocations = new System.Collections.Generic.List<FightBattleStatusSkillInvocation>();
                FightStatusTriggerRuntime.ApplyKillSkills(killer, owner,
                    statusCatalog?.GetStatusApplicationSkillContext(status.RootSkillId), units,
                    statusCatalog, random, invocations);
                if (invocations.Count > 0)
                {
                    ExecuteConfiguredStatusSkills(invocations, context.Casts, context.DamageEvents,
                        context.Movements, ref delay, out float nestedDuration, out float nestedActionDuration);
                    duration = Math.Max(duration, nestedDuration);
                    actionDuration = Math.Max(actionDuration, nestedActionDuration);
                }
            }
            SynchronizeTurn(owner);
            context.Duration = Math.Max(context.Duration, Math.Max(delay, duration));
            context.ActionDuration = Math.Max(context.ActionDuration, actionDuration);
        }

        private void OnStatusStackChanged(FightBattleStatusState status)
        {
            if (status != null && unitById.TryGetValue(status.OwnerId, out var statusOwner))
            {
                RecordGridStatus(statusOwner, status, FightBattleGridViewEventKind.StatusUpdate);
                RecordStatusView(statusOwner, status, FightBattleStatusViewEventKind.Update);
            }
            if (status == null || !status.HasStackCountTrigger
                || !unitById.TryGetValue(status.OwnerId, out var owner)) return;
            status.StackCountStartChecked = true;
            FightStatusTriggerRuntime.ApplyStackCount(owner, status, statusCatalog, units, random,
                movementStartContext == null ? null : (Action<System.Collections.Generic.List<FightBattleStatusSkillInvocation>>)ExecuteHpStartupSkills);
            ApplyMissingStatusStackChange(status);
        }
    }
}
