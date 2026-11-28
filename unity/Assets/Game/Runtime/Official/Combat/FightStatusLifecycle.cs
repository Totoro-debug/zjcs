using System;
using System.Collections.Generic;

namespace Zjcs.Combat.Official
{
    [Flags]
    public enum FightStatusEndReason
    {
        None = 0,
        Removed = 1,
        RoundExpired = 2,
        TimerExpired = 4,
        Expired = RoundExpired | TimerExpired,
        Dispelled = 8,
        Replaced = 16,
        Consumed = 32
    }

    /// <summary>
    /// Base status lifetime and stack arithmetic from <c>FightStatusComponentInfo</c>, with the
    /// user-confirmed offline source identity/renewal policy. Component effects use their handlers.
    /// </summary>
    public static class FightStatusLifecycle
    {
        public const int TargetNone = 0;
        public const int TargetCreator = 1;
        public const int TargetApplicator = 2;
        public const int TargetCreatorMaster = 3;
        public const int TargetApplicatorMaster = 4;

        public const int TimingStart = 0;
        public const int TimingEnd = 1;

        public const int BehaviourParallel = 0;
        public const int BehaviourImmediate = 1;
        public const int BehaviourDiscard = 2;

        // Common.EFightStatusForbiddenType, including combined independent reasons.
        public const int ForbiddenApplicatorDie = 1, ForbiddenMutex = 2,
            ForbiddenStatusTrigger = 4, ForbiddenEffectInSequence = 8;

        public static int NextInstanceId(FightBattleUnitState owner)
        {
            int highest = 0;
            if (owner.Statuses != null)
                foreach (FightBattleStatusState status in owner.Statuses)
                    if (status != null && status.InstanceId > highest) highest = status.InstanceId;
            return checked(highest + 1);
        }

        public static bool SetForbidden(FightBattleUnitState unit, FightBattleStatusState status,
            int type, bool value)
        {
            if (unit == null || status == null || !unit.Statuses.Contains(status)
                || type == ForbiddenApplicatorDie && !status.ForbiddenOnApplicatorDie) return false;
            bool before = status.ForbiddenType != 0;
            status.ForbiddenType = value ? status.ForbiddenType | type : status.ForbiddenType & ~type;
            if (before == (status.ForbiddenType != 0)) return false;
            // The original event carries the previous overall forbidden value.
            unit.StatusForbiddenChanged?.Invoke(unit, status, before);
            if (status.ForbiddenType == 0) FightStatusLifeReduction.OnApplied(unit, status);
            return true;
        }

        /// <summary>Initializes the official round bookkeeping when the status is first applied.</summary>
        public static void Initialize(FightBattleStatusState status, int round)
        {
            if (status == null || status.StartRound >= 0) return;
            status.StartRound = round;
            if (!status.DurationPreparedBeforeStart) status.CurDurationRound = status.DurationRound;
            status.DurationPreparedBeforeStart = false;
        }

        /// <summary>
        /// Remaining rounds, matching <c>FightStatusController</c>: <c>Max(0, CurDurationRound -
        /// (round - StartRound))</c>; negative configured duration means infinite (-1).
        /// </summary>
        public static int LeftRound(FightBattleStatusState status, int round)
        {
            if (status == null) return 0;
            if (status.DurationRound < 0) return -1;
            int start = status.StartRound < 0 ? round : status.StartRound;
            return Math.Max(0, status.CurDurationRound - (round - start));
        }

        public static bool IsExpired(FightBattleStatusState status, int round)
        {
            return status != null && status.DurationRound >= 0 && LeftRound(status, round) <= 0;
        }

        /// <summary>
        /// FightStatusController.CalcStatusRemainRound reads the status RoundComp, which can belong
        /// to its creator, applicator or either master. Without that component the original UI
        /// returns the configured duration, rather than using the displayed unit's round.
        /// </summary>
        public static int IconRemainingRound(FightBattleStatusState status,
            IReadOnlyList<FightBattleUnitState> units)
        {
            if (status == null) return 0;
            if (status.DurationRound < 0) return status.DurationRound;
            int clockId = ResolveTargetUnitId(status, units);
            if (clockId > 0 && units != null)
                foreach (FightBattleUnitState unit in units)
                    if (unit != null && unit.Id == clockId && unit.SkillState != null)
                        return Math.Max(0, status.CurDurationRound
                            - (unit.SkillState.Round - status.StartRound));
            return status.DurationRound;
        }

        /// <summary>
        /// Official stacking extension (<c>UpdateStatusRound</c>): the remaining time is added to the
        /// configured duration and capped by <c>MaxAddDurationRound</c>.
        /// </summary>
        public static void ExtendDurationOnStack(FightBattleStatusState status, int round)
        {
            if (status == null || status.DurationRound < 0 || !status.IsAddDurationRound) return;
            int start = status.StartRound < 0 ? round : status.StartRound;
            long remaining = status.CurDurationRound - ((long)round - start);
            long duration = Math.Min(status.DurationRound + remaining, status.MaxAddDurationRound);
            status.CurDurationRound = (int)Math.Max(int.MinValue, duration);
            status.StartRound = round;
            // FightStatusStackRoundModification always emits OnStackRound, including
            // when the duration cap leaves the resulting duration unchanged.
            if (status.HasRoundStartTrigger && status.RoundStartMergeMaxCountOnStackRound)
                status.RoundStartStackRoundCount++;
        }

        /// <summary>FightStatusRoundStartComponent.mMaxCount, independent of status layer stacks.</summary>
        public static int RoundStartMaximumCount(FightBattleStatusState status)
        {
            return status == null ? 0 : status.RoundStartMaxCount * status.RoundStartStackRoundCount;
        }

        /// <summary>Official FightStatusRoundStartComponent.GetRemainCount.</summary>
        public static int RoundStartRemainingCount(FightBattleStatusState status)
        {
            int maximum = RoundStartMaximumCount(status);
            return maximum < 0 ? -1 : maximum - (status?.RoundStartTriggeredCount ?? 0);
        }

        public static void ResetDurationOnStack(FightBattleStatusState status, int round)
        {
            if (status == null) return;
            status.StartRound = round;
            status.CurDurationRound = status.DurationRound;
        }

        /// <summary>Adds stacks up to <see cref="FightBattleStatusState.MaxStackedCount"/>.</summary>
        public static int AddStack(FightBattleStatusState status, int delta)
        {
            if (status == null || !status.IsOpenStack || delta == 0) return 0;
            if (status.SharedStackId > 0)
                throw new InvalidOperationException("Shared stack changes require their owner.");
            return AddStack(null, status, delta);
        }

        public static int AddStack(FightBattleUnitState owner, FightBattleStatusState status, int delta)
        {
            if (status == null || !status.IsOpenStack || delta == 0) return 0;
            int previous = status.StackCount;
            int limit = status.MaxStackedCount > 0 ? status.MaxStackedCount : int.MaxValue;
            int next = (int)Math.Min(limit, Math.Max(0L, previous + (long)delta));
            status.StackCount = previous + FightStatusSharedStacks.Constrain(owner, status, next - previous);
            FightStatusPropertyRuntime.OnStackChanged(status, previous);
            return status.StackCount - previous;
        }

        public static int ResolveTargetUnitId(FightBattleStatusState status,
            IReadOnlyList<FightBattleUnitState> units)
        {
            return status == null ? 0 : ResolveTargetUnitId(status, status.RoundTarget, units);
        }

        public static int ResolveTargetUnitId(FightBattleStatusState status, int targetType,
            IReadOnlyList<FightBattleUnitState> units)
        {
            if (status == null) return 0;
            switch (targetType)
            {
                case TargetCreator:
                    return status.CreatorId;
                case TargetApplicator:
                    return status.OwnerId;
                case TargetCreatorMaster:
                    return MasterOf(status.CreatorId, units);
                case TargetApplicatorMaster:
                    return MasterOf(status.OwnerId, units);
                default:
                    return 0;
            }
        }

        private static int MasterOf(int unitId, IReadOnlyList<FightBattleUnitState> units)
        {
            if (units == null || unitId <= 0) return 0;
            for (int i = 0; i < units.Count; i++)
                if (units[i] != null && units[i].Id == unitId) return units[i].MasterId;
            return 0;
        }

        /// <summary>
        /// Applies a status template using the confirmed same-entity/skill renewal policy,
        /// retaining the official configured layer and duration arithmetic.
        /// </summary>
        public static FightBattleStatusState Apply(FightBattleUnitState unit,
            FightBattleStatusState template, int round, int instanceId,
            FightRandomStream random = null)
        {
            if (unit == null) throw new ArgumentNullException(nameof(unit));
            if (template == null) throw new ArgumentNullException(nameof(template));
            if (unit.IsVoodooDoll && template.StatusType == 1) return null;
            if (unit.StatusApplicationRejected?.Invoke(template) == true) return null;
            if (unit.Statuses == null) unit.Statuses = new List<FightBattleStatusState>();
            var origin = FightBattleStatusOrigin.Resolve(template);
            template.CreatorCharacterType = ResolveCreatorCharacterType(unit, template, origin);
            FightPortableFlameRules.ReplaceDifferentSource(unit, template, origin);
            FightBattleStatusState existing = FindMatchingStatus(unit, template, origin);
            if (existing != null)
            {
                // Confirmed offline identity rule: distinct entities/skills coexist. A repeat
                // from the same entity and skill keeps the live instance and its accumulated effects.
                RefreshExisting(unit, existing, template, origin, round);
                if (existing.IsOpenStack) FightStatusCooldownRuntime.Invoke(unit, existing, random);
                RecordApplication(unit, template);
                FightHealingStackReduction.Apply(unit, existing);
                unit.StatusApplied?.Invoke(unit, existing);
                return existing;
            }
            var applied = new FightBattleStatusState
            {
                InstanceId = instanceId,
                Origin = origin.Copy(),
                Components = template.Components?.Copy() ?? new FightBattleStatusComponentState(),
                ClassId = template.ClassId,
                StatusType = template.StatusType,
                RemoveApplyEntityOnEnd = template.RemoveApplyEntityOnEnd,
                EndActionReasons = template.EndActionReasons,
                ActionType = template.ActionType,
                HasBackToLifeComponent = template.HasBackToLifeComponent,
                HasDieComponent = template.HasDieComponent,
                SkillReplay = template.SkillReplay?.Copy(),
                DurationRound = template.DurationRound,
                CurDurationRound = template.DurationRound,
                StartRound = round,
                RoundTarget = template.RoundTarget,
                RoundUpdateTiming = template.RoundUpdateTiming,
                RemoveAtRoundTargetDestroy = template.RemoveAtRoundTargetDestroy,
                RemoveAtRoundTargetDie = template.RemoveAtRoundTargetDie,
                RemoveAtApplyEnded = template.RemoveAtApplyEnded,
                ActionBehOfSameStatus = template.ActionBehOfSameStatus,
                CanDispersed = template.CanDispersed,
                IsAddDurationRound = template.IsAddDurationRound,
                MaxAddDurationRound = template.MaxAddDurationRound,
                IsResetDurationWhenStack = template.IsResetDurationWhenStack,
                ScalePropWhenChangeStacked = template.ScalePropWhenChangeStacked,
                ApplyIgnoreResilience = template.ApplyIgnoreResilience,
                ForbiddenOnApplicatorDie = template.ForbiddenOnApplicatorDie,
                ForbiddenType = template.ForbiddenType,
                AiMoreHit = template.AiMoreHit,
                HasCreatorDamageBoost = template.HasCreatorDamageBoost,
                DamageProcess = template.DamageProcess == null ? null : template.DamageProcess.Copy(),
                FollowRoundUpdateTimingOnGlobalRound = template.FollowRoundUpdateTimingOnGlobalRound,
                IsFixedProp = template.IsFixedProp,
                SharedStackId = template.SharedStackId,
                SharedStackLimit = template.SharedStackLimit,
                StackCount = template.StackCount,
                AddStackedCount = template.AddStackedCount,
                AddStackedRandomMinCount = template.AddStackedRandomMinCount,
                AddStackedRandomMaxCount = template.AddStackedRandomMaxCount,
                MaxStackedCount = template.MaxStackedCount,
                HasStackCountTrigger = template.HasStackCountTrigger,
                StackCountRulesSupported = template.StackCountRulesSupported,
                StackCountSkillsResolved = template.StackCountSkillsResolved,
                StackCountStartChecked = template.StackCountStartChecked,
                StackCountThreshold = template.StackCountThreshold,
                StackCountMaxTriggers = template.StackCountMaxTriggers,
                StackCountTriggered = template.StackCountTriggered,
                StackCountRemoveOnMax = template.StackCountRemoveOnMax,
                StackCountStatuses = CopyTriggers(template.StackCountStatuses),
                StackCountSkills = CopyTriggers(template.StackCountSkills),
                IsOpenStack = template.IsOpenStack,
                OwnerId = unit.Id,
                CreatorId = template.CreatorId,
                CreatorCharacterType = template.CreatorCharacterType,
                RootSkillId = template.RootSkillId,
                ApplyingSkillItemId = template.ApplyingSkillItemId,
                ReportSource = template.ReportSource == null ? null : template.ReportSource.Copy(),
                SourceSkillRank = template.SourceSkillRank,
                SourceSkillLevel = template.SourceSkillLevel,
                SourceSubRank = template.SourceSubRank,
                PropertyDefinitionResolved = template.PropertyDefinitionResolved,
                HasPropertyComponent = template.HasPropertyComponent,
                SourceProperties = template.SourceProperties == null ? null : Copy(template.SourceProperties),
                ReplacementProperties = FightStatusPropertyModifiers.Copy(template.ReplacementProperties),
                BlessPropertyScales = FightStatusPropertyModifiers.Copy(template.BlessPropertyScales),
                StatusConfigProperties = template.StatusConfigProperties == null
                    ? null : Copy(template.StatusConfigProperties),
                StatusProperties = template.StatusProperties == null ? null : Copy(template.StatusProperties),
                PropertyTransitions = CopyTransitions(template.PropertyTransitions),
                ResolvedProperties = template.ResolvedProperties == null ? null : Copy(template.ResolvedProperties),
                HpTriggerPer = template.HpTriggerPer,
                HpTriggerMaxCount = template.HpTriggerMaxCount,
                HpTriggeredCount = template.HpTriggeredCount,
                HpTriggerAtStart = template.HpTriggerAtStart,
                HpTriggerStatuses = Copy(template.HpTriggerStatuses),
                HpTriggerSkills = Copy(template.HpTriggerSkills),
                HasHpLessThan = template.HasHpLessThan,
                HpLessThan = template.HpLessThan,
                HpLessThanPercentage = template.HpLessThanPercentage,
                HpLessThanInvokeOnDie = template.HpLessThanInvokeOnDie,
                HpLessThanTryAtStart = template.HpLessThanTryAtStart,
                HpLessThanMaxCount = template.HpLessThanMaxCount,
                HpLessThanTriggeredCount = template.HpLessThanTriggeredCount,
                HpLessThanCrossingInitialized = template.HpLessThanCrossingInitialized,
                HpLessThanCrossingArmed = template.HpLessThanCrossingArmed,
                HpLessThanCrossingLastHp = template.HpLessThanCrossingLastHp,
                HpLessThanAutoDestroy = template.HpLessThanAutoDestroy,
                HpLessThanCheckExistForbidden = template.HpLessThanCheckExistForbidden,
                HpLessThanNotMeetRemoveStatus = template.HpLessThanNotMeetRemoveStatus,
                HpLessThanTargetType = template.HpLessThanTargetType,
                HpLessThanTryAfterInvoke = template.HpLessThanTryAfterInvoke,
                HpLessThanChangeStackResolved = template.HpLessThanChangeStackResolved,
                HpLessThanChangeStackRate = template.HpLessThanChangeStackRate,
                HpLessThanChangeStackUnit = template.HpLessThanChangeStackUnit,
                HpLessThanReportSkillTriggerCount = template.HpLessThanReportSkillTriggerCount,
                HpLessThanCharacterTypes = Copy(template.HpLessThanCharacterTypes),
                HpLessThanDeactivatePassiveSkills = Copy(template.HpLessThanDeactivatePassiveSkills),
                HpLessThanActivatePassiveSkills = Copy(template.HpLessThanActivatePassiveSkills),
                HpLessThanStatuses = CopyTriggers(template.HpLessThanStatuses),
                HpLessThanSkills = CopyTriggers(template.HpLessThanSkills),
                HpLessThanReplacementProperties = FightStatusPropertyModifiers.Copy(
                    template.HpLessThanReplacementProperties),
                HasHpLimit = template.HasHpLimit,
                HpLimitLowerLimit = template.HpLimitLowerLimit,
                HpLimitMaxCount = template.HpLimitMaxCount,
                HpLimitTriggeredCount = template.HpLimitTriggeredCount,
                HpLimitAutoRemove = template.HpLimitAutoRemove,
                HpLimitAutoRemoveImmediately = template.HpLimitAutoRemoveImmediately,
                HpLimitExecuteOrder = template.HpLimitExecuteOrder,
                HpLimitListenerType = template.HpLimitListenerType,
                HpLimitPassTriggerTarget = template.HpLimitPassTriggerTarget,
                HpLimitStatuses = CopyTriggers(template.HpLimitStatuses),
                HpLimitSkills = CopyTriggers(template.HpLimitSkills),
                HpLimitReplacementProperties = FightStatusPropertyModifiers.Copy(
                    template.HpLimitReplacementProperties),
                HpLimitInvokes = CopyInvokes(template.HpLimitInvokes),
                HasRoundStartTrigger = template.HasRoundStartTrigger,
                RoundStartRulesSupported = template.RoundStartRulesSupported,
                RoundStartListenTarget = template.RoundStartListenTarget,
                RoundStartDelayRound = template.RoundStartDelayRound,
                RoundStartDelayRoundType = template.RoundStartDelayRoundType,
                RoundStartDelayRulesResolved = template.RoundStartDelayRulesResolved,
                RoundStartFilterRulesResolved = template.RoundStartFilterRulesResolved,
                RoundStartForbiddenRulesResolved = template.RoundStartForbiddenRulesResolved,
                RoundStartTryAtNotForbidden = template.RoundStartTryAtNotForbidden,
                RoundStartRequiresFriendWithoutStatuses = template.RoundStartRequiresFriendWithoutStatuses,
                RoundStartFriendIncludeApplicator = template.RoundStartFriendIncludeApplicator,
                RoundStartFriendExcludedStatuses = Copy(template.RoundStartFriendExcludedStatuses),
                RoundStartRate = template.RoundStartRate,
                RoundStartMaxCount = template.RoundStartMaxCount,
                RoundStartMergeMaxCountOnStackRound = template.RoundStartMergeMaxCountOnStackRound,
                RoundStartStackRoundCount = template.RoundStartStackRoundCount,
                RoundStartMergeRulesResolved = template.RoundStartMergeRulesResolved,
                RoundStartMeetCount = template.RoundStartMeetCount,
                RoundStartResetMeetCountOnInvoke = template.RoundStartResetMeetCountOnInvoke,
                RoundStartMeetRulesResolved = template.RoundStartMeetRulesResolved,
                RoundStartRandomOneStatus = template.RoundStartRandomOneStatus,
                RoundStartRandomRulesResolved = template.RoundStartRandomRulesResolved,
                RoundStartSourceRulesResolved = template.RoundStartSourceRulesResolved,
                RoundStartTriggeredCount = template.RoundStartTriggeredCount,
                RoundStartTryAtStart = template.RoundStartTryAtStart,
                RoundStartDefinitionResolved = template.RoundStartDefinitionResolved,
                RoundStartTargetRulesResolved = template.RoundStartTargetRulesResolved,
                RoundStartPropTargetRulesResolved = template.RoundStartPropTargetRulesResolved,
                RoundStartPhase = template.RoundStartPhase,
                RoundStartExcludedTargetStatuses = new List<int>(template.RoundStartExcludedTargetStatuses),
                RoundStartRemoveWhenNotEnoughTimes = template.RoundStartRemoveWhenNotEnoughTimes,
                RoundStartSkills = CopyTriggers(template.RoundStartSkills),
                RoundStartStatuses = CopyTriggers(template.RoundStartStatuses),
                HasRoundEndTrigger = template.HasRoundEndTrigger,
                RoundEndRulesSupported = template.RoundEndRulesSupported,
                RoundEndListenTarget = template.RoundEndListenTarget,
                RoundEndMaxCount = template.RoundEndMaxCount,
                RoundEndTriggeredCount = template.RoundEndTriggeredCount,
                RoundEndAutoRemove = template.RoundEndAutoRemove,
                RoundEndEntityCount = template.RoundEndEntityCount?.Copy(),
                RoundEndSkills = CopyTriggers(template.RoundEndSkills),
                HasSkillStartTrigger = template.HasSkillStartTrigger,
                SkillStartRulesSupported = template.SkillStartRulesSupported,
                SkillStartSource = template.SkillStartSource,
                SkillStartMaxCount = template.SkillStartMaxCount,
                SkillStartTriggeredCount = template.SkillStartTriggeredCount,
                SkillStartActionTypes = Copy(template.SkillStartActionTypes),
                SkillStartSkills = CopyTriggers(template.SkillStartSkills),
                HasSkillEndTrigger = template.HasSkillEndTrigger,
                SkillEndRulesSupported = template.SkillEndRulesSupported,
                SkillEndLegacyStatusId = template.SkillEndLegacyStatusId,
                SkillEndMetCount = template.SkillEndMetCount,
                SkillEndMetCountProgress = template.SkillEndMetCountProgress,
                SkillEndTriggeredCount = template.SkillEndTriggeredCount,
                SkillEndFilteredActionTypes = Copy(template.SkillEndFilteredActionTypes),
                SkillEndStatuses = CopyTriggers(template.SkillEndStatuses),
                HasActionEndTrigger = template.HasActionEndTrigger,
                ActionEndRulesSupported = template.ActionEndRulesSupported,
                ActionEndTargetTypeAllEnd = template.ActionEndTargetTypeAllEnd,
                ActionEndRate = template.ActionEndRate,
                ActionEndTriggeredCount = template.ActionEndTriggeredCount,
                ActionEndActionTypes = Copy(template.ActionEndActionTypes),
                ActionEndSkills = CopyTriggers(template.ActionEndSkills),
                HasKillSkill = template.HasKillSkill,
                KillSkillRulesSupported = template.KillSkillRulesSupported,
                KillSkillRate = template.KillSkillRate,
                KillSkillEntityId = template.KillSkillEntityId,
                KillSkillStatusEntityId = template.KillSkillStatusEntityId,
                KillSkillTargetDiePos = template.KillSkillTargetDiePos,
                KillSkillCustomOverflowDamage = template.KillSkillCustomOverflowDamage,
                KillSkillUseCustomDamage = template.KillSkillUseCustomDamage,
                KillSkillCustomDamagePropertyId = template.KillSkillCustomDamagePropertyId,
                KillSkillCharacterTypeDamageScales =
                    FightBattleKillDamageScale.CopyAll(template.KillSkillCharacterTypeDamageScales),
                KillSkillMaxCount = template.KillSkillMaxCount,
                KillSkillResetCountEveryRound = template.KillSkillResetCountEveryRound,
                KillSkillTriggeredCount = template.KillSkillTriggeredCount,
                KillSkillScaleDamageByCharacterTypeOnPvp = template.KillSkillScaleDamageByCharacterTypeOnPvp,
                KillSkillFilterSelf = template.KillSkillFilterSelf,
                KillSkillFilterClassIds = Copy(template.KillSkillFilterClassIds),
                HasMoveNear = template.HasMoveNear,
                MoveNearRulesSupported = template.MoveNearRulesSupported,
                MoveNearRate = template.MoveNearRate,
                MoveNearSkillId = template.MoveNearSkillId,
                MoveNearRange = template.MoveNearRange == null ? new List<FightGridPoint>()
                    : new List<FightGridPoint>(template.MoveNearRange),
                MoveNearTryAtRound = template.MoveNearTryAtRound,
                MoveNearTryAtMoved = template.MoveNearTryAtMoved,
                MoveNearTryAtEnterRange = template.MoveNearTryAtEnterRange,
                MoveNearTryAtStandRound = template.MoveNearTryAtStandRound,
                MoveNearTryAtStart = template.MoveNearTryAtStart,
                MoveNearTryAtInRangeMove = template.MoveNearTryAtInRangeMove,
                MoveNearMaxCount = template.MoveNearMaxCount,
                MoveNearTargetType = template.MoveNearTargetType,
                MoveNearMaxCountEachRound = template.MoveNearMaxCountEachRound,
                MoveNearTriggeredCount = template.MoveNearTriggeredCount,
                MoveNearRoundTriggeredCount = template.MoveNearRoundTriggeredCount,
                MoveNearStartTriggered = template.MoveNearStartTriggered,
                MoveNearCharacterTypes = Copy(template.MoveNearCharacterTypes),
                MoveNearSkillTriggerDelayTime = template.MoveNearSkillTriggerDelayTime,
                MoveNearNoTriggerIfRoleDie = template.MoveNearNoTriggerIfRoleDie,
                MoveNearOnlyFirstInPosition = template.MoveNearOnlyFirstInPosition,
                MoveNearEnterRangeCauseFilter = template.MoveNearEnterRangeCauseFilter,
                MoveNearSkillTriggerImmediately = template.MoveNearSkillTriggerImmediately,
                MoveNearSkills = CopyTriggers(template.MoveNearSkills),
                HasMoveRange = template.HasMoveRange,
                MoveRangeRulesSupported = template.MoveRangeRulesSupported,
                MoveRangeOffsets = template.MoveRangeOffsets == null ? new List<FightGridPoint>()
                    : new List<FightGridPoint>(template.MoveRangeOffsets),
                MoveRangeTargetType = template.MoveRangeTargetType,
                MoveRangeExcludeDead = template.MoveRangeExcludeDead,
                MoveRangeCharacterTypes = Copy(template.MoveRangeCharacterTypes),
                MoveRangeFindAllInCell = template.MoveRangeFindAllInCell,
                MoveRangeFilterClassIds = Copy(template.MoveRangeFilterClassIds),
                MoveRangeUnlimited = template.MoveRangeUnlimited,
                MoveRangeHandleType = template.MoveRangeHandleType,
                MoveRangeCheckEveryRound = template.MoveRangeCheckEveryRound,
                MoveRangeTargetCount = template.MoveRangeTargetCount,
                MoveRangeMaxStack = template.MoveRangeMaxStack,
                MoveRangeCloseStatuses = CopyTriggers(template.MoveRangeCloseStatuses),
                MoveRangeMeetStatuses = CopyTriggers(template.MoveRangeMeetStatuses),
                MoveRangeNotMeetStatuses = CopyTriggers(template.MoveRangeNotMeetStatuses),
                MoveRangeCountStatuses = CopyTriggers(template.MoveRangeCountStatuses),
                MoveRangeLastTargetCount = template.MoveRangeLastTargetCount,
                MoveRangeInsideUnitIds = template.MoveRangeInsideUnitIds == null
                    ? new HashSet<int>() : new HashSet<int>(template.MoveRangeInsideUnitIds),
                HasRoundCheckSkill = template.HasRoundCheckSkill,
                RoundCheckSkillRulesSupported = template.RoundCheckSkillRulesSupported,
                RoundCheckSkillListenTarget = template.RoundCheckSkillListenTarget,
                RoundCheckSkillSkills = CopyTriggers(template.RoundCheckSkillSkills),
                HasActionStartTrigger = template.HasActionStartTrigger,
                ActionStartRulesSupported = template.ActionStartRulesSupported,
                ActionStartRate = template.ActionStartRate,
                ActionStartActionTypes = Copy(template.ActionStartActionTypes),
                ActionStartSkills = CopyTriggers(template.ActionStartSkills),
                ActionStartTriggeredCount = template.ActionStartTriggeredCount,
                HasRoleSummonCount = template.HasRoleSummonCount,
                RoleSummonCountRulesSupported = template.RoleSummonCountRulesSupported,
                RoleSummonCountUpdateStack = template.RoleSummonCountUpdateStack,
                RoleSummonCountLimit = template.RoleSummonCountLimit,
                RoleSummonCountStatus = template.RoleSummonCountStatus == null ? null
                    : CopyTriggers(new List<FightBattleStatusStateTrigger>
                        { template.RoleSummonCountStatus })[0],
                RoleSummonCountLastCount = template.RoleSummonCountLastCount,
                HasRoleDieTrigger = template.HasRoleDieTrigger,
                RoleDieRulesSupported = template.RoleDieRulesSupported,
                RoleDieCharacterTypes = Copy(template.RoleDieCharacterTypes),
                RoleDieTryAtRemove = template.RoleDieTryAtRemove,
                RoleDieTryHighestCombatRatingAtPlay = template.RoleDieTryHighestCombatRatingAtPlay,
                RoleDieSameFaction = template.RoleDieSameFaction,
                RoleDieMasterType = template.RoleDieMasterType,
                RoleDieUniqueRole = template.RoleDieUniqueRole,
                RoleDieMaxCount = template.RoleDieMaxCount,
                RoleDieMeetCount = template.RoleDieMeetCount,
                RoleDieMeetProgress = template.RoleDieMeetProgress,
                RoleDieResetCountEveryRound = template.RoleDieResetCountEveryRound,
                RoleDieTriggeredCount = template.RoleDieTriggeredCount,
                RoleDieSeenUnitIds = template.RoleDieSeenUnitIds == null
                    ? new HashSet<int>() : new HashSet<int>(template.RoleDieSeenUnitIds),
                RoleDieSkills = CopyTriggers(template.RoleDieSkills),
                RoleDieStatuses = CopyTriggers(template.RoleDieStatuses),
                HasConsumeStackSkillDamageScale = template.HasConsumeStackSkillDamageScale,
                ConsumeStackSkillDamageScaleRulesSupported =
                    template.ConsumeStackSkillDamageScaleRulesSupported,
                ConsumeStackSkillDamageScaleValuePerStack =
                    template.ConsumeStackSkillDamageScaleValuePerStack,
                ConsumeStackSkillDamageStatusId = template.ConsumeStackSkillDamageStatusId,
                ConsumeStackSkillDamageMinStackCount =
                    template.ConsumeStackSkillDamageMinStackCount,
                ConsumeStackSkillDamageConsumeCount = template.ConsumeStackSkillDamageConsumeCount,
                ConsumeStackSkillDamageScaleByStatusTypeCount =
                    template.ConsumeStackSkillDamageScaleByStatusTypeCount,
                ConsumeStackSkillDamageRemoveOnSkillEnd =
                    template.ConsumeStackSkillDamageRemoveOnSkillEnd,
                ConsumeStackSkillDamageTriggerSkillIds =
                    Copy(template.ConsumeStackSkillDamageTriggerSkillIds),
                ConsumeStackSkillDamageConsumedCount = template.ConsumeStackSkillDamageConsumedCount,
                ConsumeStackSkillDamageTriggered = template.ConsumeStackSkillDamageTriggered,
                HasActionExist = template.HasActionExist,
                ActionExistRulesSupported = template.ActionExistRulesSupported,
                ActionExistStatusId = template.ActionExistStatusId,
                ActionExistConditions = Copy(template.ActionExistConditions),
                ActionExistAppliedStatusInstanceId = template.ActionExistAppliedStatusInstanceId,
                IsActionExistGenerated = template.IsActionExistGenerated,
                ActionExistSourceInstanceId = template.ActionExistSourceInstanceId,
                HasConsumeStackCount = template.HasConsumeStackCount,
                ConsumeStackCountRulesSupported = template.ConsumeStackCountRulesSupported,
                ConsumeStackCountTargetStatusId = template.ConsumeStackCountTargetStatusId,
                ConsumeStackCountThreshold = template.ConsumeStackCountThreshold,
                ConsumeStackCountProgress = template.ConsumeStackCountProgress,
                ConsumeStackCountStatuses = CopyTriggers(template.ConsumeStackCountStatuses),
                HasHpAccDecrease = template.HasHpAccDecrease,
                AccumulatedDamage = template.AccumulatedDamage?.Copy(),
                HpAccUnitHp = template.HpAccUnitHp,
                HpAccUnitHpPercentage = template.HpAccUnitHpPercentage,
                HpAccResetAtRoundEnd = template.HpAccResetAtRoundEnd,
                HpAccMaxCount = template.HpAccMaxCount,
                HpAccUpdateHpPerOnCure = template.HpAccUpdateHpPerOnCure,
                HpAccDamageAccumulated = template.HpAccDamageAccumulated,
                HpAccTriggeredCount = template.HpAccTriggeredCount,
                HpAccTriggerStatuses = CopyTriggers(template.HpAccTriggerStatuses),
                HpAccTriggerSkills = CopyTriggers(template.HpAccTriggerSkills),
                HasUnflinchingOnDamageComponent = template.HasUnflinchingOnDamageComponent,
                UnflinchingOnDamageRate = template.UnflinchingOnDamageRate,
                HasSkillCooldownModify = template.HasSkillCooldownModify,
                SkillCooldownModify = template.SkillCooldownModify,
                SkillCooldownModifyIsRandom = template.SkillCooldownModifyIsRandom,
                SkillCooldownModifyCount = template.SkillCooldownModifyCount,
                SkillCooldownModifyOffset = template.SkillCooldownModifyOffset,
                SkillCooldownModifySkills = CopyTriggers(template.SkillCooldownModifySkills),
                SkillCooldownActionPendingCount = template.SkillCooldownActionPendingCount,
                HasPermanentSkillCooldownReduction = template.HasPermanentSkillCooldownReduction,
                PermanentSkillCooldownReduction = template.PermanentSkillCooldownReduction,
                SkillConditionRulesSupported = template.SkillConditionRulesSupported,
                SkillConditionRules = Copy(template.SkillConditionRules),
                SummonConditionPools = Copy(template.SummonConditionPools),
                ConditionalSkills = Copy(template.ConditionalSkills),
                HasDamageCustomProps = template.HasDamageCustomProps,
                DamageCustomPropsRate = template.DamageCustomPropsRate,
                DamageCustomPropsDmgGreaterMaxHpPer = template.DamageCustomPropsDmgGreaterMaxHpPer,
                DamageCustomPropsMaxCount = template.DamageCustomPropsMaxCount,
                DamageCustomPropsAutoRemove = template.DamageCustomPropsAutoRemove,
                DamageCustomPropsCheckSkillTrigger = template.DamageCustomPropsCheckSkillTrigger,
                DamageCustomPropsPropertyId = template.DamageCustomPropsPropertyId,
                DamageCustomPropsPhase = template.DamageCustomPropsPhase,
                DamageCustomPropsTriggeredCount = template.DamageCustomPropsTriggeredCount,
                DamageReducePer = template.DamageReducePer == null
                    ? null : template.DamageReducePer.Clone(),
                ShieldKind = template.ShieldKind,
                ShieldRate = template.ShieldRate,
                ShieldDamageGreaterMaxHpPer = template.ShieldDamageGreaterMaxHpPer,
                ShieldDestroyedSkillId = template.ShieldDestroyedSkillId,
                ShieldInitialCount = template.ShieldInitialCount,
                ShieldRemainCount = template.ShieldRemainCount,
                ShieldKeepRemainValue = template.ShieldKeepRemainValue,
                ShieldIgnoreValue = template.ShieldIgnoreValue,
                ShieldUsesCustomValue = template.ShieldUsesCustomValue,
                CustomShieldValue = template.CustomShieldValue,
                ShieldValue = template.ShieldValue,
                ShieldRemainValue = template.ShieldRemainValue,
                ShieldInitialized = template.ShieldInitialized,
                ShieldGrantPending = template.ShieldKind != FightBattleShieldKind.None,
                HasLogicComponent = template.HasLogicComponent,
                LogicDefinitionResolved = template.LogicDefinitionResolved,
                LogicRulesSupported = template.LogicRulesSupported,
                LogicDefinitionJson = template.LogicDefinitionJson,
                LogicSelfInitialized = template.LogicSelfInitialized,
                LogicStartInitialized = template.LogicStartInitialized,
                ElementHarmonyStartChecked = template.ElementHarmonyStartChecked,
                LogicTriggeredCount = template.LogicTriggeredCount,
                LogicBlackboard = CopyLogicBlackboard(template.LogicBlackboard),
                FalloffTarget = template.FalloffTarget,
                DamageId = template.DamageId,
                RootSkillIds = template.RootSkillIds == null ? Array.Empty<int>() : (int[])template.RootSkillIds.Clone(),
                SkillEntityClassId = template.SkillEntityClassId,
                IsCheckSkillTrigger = template.IsCheckSkillTrigger,
                RemoveOnSourceSkillStart = template.RemoveOnSourceSkillStart,
                NumOfStart = template.NumOfStart,
                MaxFalloffCount = template.MaxFalloffCount,
                FalloffPercent = template.FalloffPercent,
                Rate = template.Rate,
                Scope = template.Scope
            };
            if (!FightStatusSharedStacks.Allocate(unit, applied)) return null;
            applied.Components.LifeReductionIdentity = 0;
            unit.Statuses.Add(applied);
            if (round >= 0) InitializeRoundStartDelay(unit, applied);
            if (applied.HasBackToLifeComponent)
            {
                long beforeHp = unit.Hp;
                unit.Hp = 1;
                unit.HpUpdated?.Invoke(unit);
                if (beforeHp < 1) unit.HpIncreased?.Invoke(unit, 1 - beforeHp);
            }
            FightStatusCooldownRuntime.Invoke(unit, applied, random);
            RecordApplication(unit, template);
            FightHealingStackReduction.Apply(unit, applied);
            unit.StatusStarted?.Invoke(unit, applied);
            FightStatusLifeReduction.OnApplied(unit, applied);
            unit.StatusApplied?.Invoke(unit, applied);
            return applied;
        }

        // Assembly attaches templates before the executor starts their lifecycle. Repeated
        // bindings still renew one source, without manufacturing status-start/CD events early.
        internal static void AttachInitial(FightBattleUnitState unit, FightBattleStatusState template)
        {
            var origin = FightBattleStatusOrigin.Resolve(template);
            template.CreatorCharacterType = ResolveCreatorCharacterType(unit, template, origin);
            var existing = FindMatchingStatus(unit, template, origin);
            if (existing == null)
            {
                if (FightStatusSharedStacks.Allocate(unit, template)) unit.Statuses.Add(template);
            }
            else if (existing.StartRound >= 0) Apply(unit, template, -1, template.InstanceId);
            else RefreshExisting(unit, existing, template, origin, -1);
        }

        private static FightBattleStatusState FindMatchingStatus(FightBattleUnitState unit,
            FightBattleStatusState template, FightBattleStatusOrigin origin)
        {
            foreach (FightBattleStatusState candidate in unit.Statuses)
                if (candidate != null && candidate.ClassId == template.ClassId
                    && FightBattleStatusOrigin.Matches(FightBattleStatusOrigin.Resolve(candidate), origin))
                    return candidate;
            return null;
        }

        private static int ResolveCreatorCharacterType(FightBattleUnitState unit,
            FightBattleStatusState template, FightBattleStatusOrigin origin)
        {
            if (template.CreatorCharacterType != 0 || template.CreatorId != unit.Id)
                return template.CreatorCharacterType;
            foreach (FightBattleStatusState status in unit.Statuses)
                if (status != null && status.CreatorCharacterType != 0
                    && FightBattleStatusOrigin.Matches(FightBattleStatusOrigin.Resolve(status), origin))
                    return status.CreatorCharacterType;
            return unit.CharacterType;
        }

        private static void RefreshExisting(FightBattleUnitState unit, FightBattleStatusState existing,
            FightBattleStatusState template, FightBattleStatusOrigin origin, int round)
        {
            int refreshRound = round;
            if (refreshRound < 0 && existing.StartRound >= 0)
            {
                if (unit.StatusRoundResolver != null) refreshRound = unit.StatusRoundResolver(template);
                else if (template.RoundTarget == TargetApplicator
                    || template.RoundTarget == TargetCreator && template.CreatorId == unit.Id)
                    refreshRound = unit.SkillState?.Round ?? 0;
                else if (template.DurationRound >= 0)
                    throw new InvalidOperationException("Refreshing this status requires its actual round clock.");
            }
            RefreshSource(existing, template, origin);
            if (existing.IsOpenStack) AddStack(unit, existing, template.StackCount > 0 ? template.StackCount : 1);
            if (existing.IsAddDurationRound) ExtendDurationOnStack(existing, refreshRound);
            else ResetDurationOnStack(existing, refreshRound);
            existing.DurationPreparedBeforeStart = refreshRound < 0;
            existing.RoundStartDelayStartRound = -1;
            if (refreshRound >= 0) InitializeRoundStartDelay(unit, existing);
            unit.StatusRefreshed?.Invoke(unit, existing);
        }

        internal static void InitializeRoundStartDelay(FightBattleUnitState owner, FightBattleStatusState status)
        {
            if (status == null || !status.HasRoundStartTrigger || status.RoundStartDelayRound <= 0
                || status.RoundStartDelayStartRound >= 0) return;
            if ((status.RoundStartDelayRoundType == 1 || status.RoundStartDelayRoundType == 2)
                && owner.RoundStartClockResolver != null)
                status.RoundStartDelayStartRound = owner.RoundStartClockResolver(status);
            else if (status.RoundStartDelayRoundType == 1 && (status.RoundStartListenTarget == TargetApplicator
                || status.RoundStartListenTarget == TargetCreator && status.CreatorId == owner.Id))
                status.RoundStartDelayStartRound = owner.SkillState.Round;
        }

        // Keep accepted applications separate from active instances: refresh/stack applications
        // count once each, including several applications before the next property rebuild.
        // Use the incoming source, which can differ from the existing instance's original creator.
        private static void RefreshSource(FightBattleStatusState existing, FightBattleStatusState template,
            FightBattleStatusOrigin origin)
        {
            existing.Origin = origin.Copy();
            existing.CreatorId = template.CreatorId;
            existing.CreatorCharacterType = template.CreatorCharacterType;
            existing.RootSkillId = template.RootSkillId;
            existing.ApplyingSkillItemId = template.ApplyingSkillItemId;
            existing.ReportSource = template.ReportSource?.Copy();
            existing.SourceSkillRank = template.SourceSkillRank;
            existing.SourceSkillLevel = template.SourceSkillLevel;
            existing.SourceSubRank = template.SourceSubRank;
            existing.SourceProperties = template.SourceProperties == null ? null : Copy(template.SourceProperties);
            existing.ReplacementProperties = FightStatusPropertyModifiers.Copy(template.ReplacementProperties);
            existing.BlessPropertyScales = FightStatusPropertyModifiers.Copy(template.BlessPropertyScales);
            // Do not replace live shield amounts, layer counts, property transitions, trigger
            // counters or resolved effects with a fresh template's initialization values.
        }

        private static void RecordApplication(FightBattleUnitState unit, FightBattleStatusState template)
        {
            if (template.StatusType < 1 || template.StatusType > 3) return;
            if (unit.PendingStatusApplications == null)
                unit.PendingStatusApplications = new List<FightBattleStatusApplicationEvent>();
            FightBattleStatusReportSource source = FightBattleStatusReportSource.Resolve(template);
            unit.PendingStatusApplications.Add(new FightBattleStatusApplicationEvent
            {
                CreatorId = source.UnitId,
                RootSkillId = source.SkillEntityId,
                ApplyingSkillItemId = source.SkillItemId,
                StatusType = template.StatusType
            });
        }

        /// <summary>
        /// Expires statuses whose official round target is the acting unit and whose update timing
        /// matches. Returns the number of removed statuses.
        /// </summary>
        public static int TickTurn(FightBattleUnitState actor, IReadOnlyList<FightBattleUnitState> units,
            int round, int timing)
        {
            if (actor == null || units == null) return 0;
            if (timing == TimingEnd)
                foreach (FightBattleStatusState status in actor.Statuses)
                    if (status != null && status.HasHpAccDecrease && status.HpAccResetAtRoundEnd)
                        status.HpAccDamageAccumulated = 0;
            if (timing == TimingStart)
                foreach (FightBattleUnitState owner in units)
                    foreach (FightBattleStatusState status in owner.Statuses)
                        if (status != null && status.KillSkillResetCountEveryRound)
                            status.KillSkillTriggeredCount = 0;
            if (timing == TimingStart)
                foreach (FightBattleUnitState owner in units)
                    foreach (FightBattleStatusState status in owner.Statuses)
                        if (status != null)
                        {
                            status.MoveNearRoundTriggeredCount = 0;
                            if (status.RoleDieResetCountEveryRound)
                            {
                                status.RoleDieTriggeredCount = 0;
                                status.RoleDieMeetProgress = 0;
                                status.RoleDieSeenUnitIds.Clear();
                            }
                        }
            int removed = 0;
            foreach (FightBattleUnitState owner in new List<FightBattleUnitState>(units))
            {
                var initialStatuses = new List<FightBattleStatusState>(owner.Statuses);
                for (int i = initialStatuses.Count - 1; i >= 0; i--)
                {
                    FightBattleStatusState status = initialStatuses[i];
                    if (status == null || !owner.Statuses.Contains(status)) continue;
                    if (status.RoundUpdateTiming != timing) continue;
                    if (ResolveTargetUnitId(status, units) != actor.Id) continue;
                    if (status.StartRound < 0) Initialize(status, round);
                    if (!IsExpired(status, round)) continue;
                    End(owner, status, naturallyExpired: true);
                    removed++;
                }
            }
            return removed;
        }

        public static bool End(FightBattleUnitState unit, FightBattleStatusState status, bool naturallyExpired = false)
            => End(unit, status, naturallyExpired ? FightStatusEndReason.RoundExpired : FightStatusEndReason.Removed);

        public static bool End(FightBattleUnitState unit, FightBattleStatusState status, FightStatusEndReason reason)
        {
            if (unit == null || status == null || unit.Statuses == null || !unit.Statuses.Remove(status)) return false;
            status.EndReason = reason;
            if (status.AccumulatedDamage != null && status.AccumulatedDamage.RulesSupported)
                unit.EndedAccumulatedDamageStatuses.Add(status);
            if (reason == FightStatusEndReason.RoundExpired && status.ClassId == 24435
                && status.Components?.ShieldExpiry?.Supported == true && status.ShieldRemainValue > 0)
            {
                if (unit.EndedShieldExpiryStatuses == null)
                    unit.EndedShieldExpiryStatuses = new List<FightBattleStatusState>();
                unit.EndedShieldExpiryStatuses.Add(status);
            }
            if (status.RemoveApplyEntityOnEnd) unit.Ended = true;
            unit.StatusEnded?.Invoke(unit, status);
            return true;
        }

        internal static bool AllowsEndAction(FightBattleStatusState status)
            => status.EndActionReasons == FightStatusEndReason.None
                || (status.EndActionReasons & status.EndReason) != 0;

        private static List<int> Copy(List<int> values)
        {
            return values == null ? new List<int>() : new List<int>(values);
        }

        private static List<FightBattleLogicBlackboardValue> CopyLogicBlackboard(
            List<FightBattleLogicBlackboardValue> values)
        {
            var result = new List<FightBattleLogicBlackboardValue>();
            if (values != null)
                foreach (FightBattleLogicBlackboardValue value in values)
                    if (value != null) result.Add(value.Copy());
            return result;
        }

        private static List<FightBattleStatusStateTrigger> CopyTriggers(
            List<FightBattleStatusStateTrigger> values)
        {
            var result = new List<FightBattleStatusStateTrigger>();
            if (values != null)
                foreach (FightBattleStatusStateTrigger value in values)
                    if (value != null)
                        result.Add(new FightBattleStatusStateTrigger
                        {
                            EntityId = value.EntityId,
                            Origin = value.Origin?.Copy(),
                            BasePercent = value.BasePercent,
                            AffectedByProp = value.AffectedByProp,
                            Source = value.Source,
                            Target = value.Target,
                            UseAI = value.UseAI,
                            TargetPos = value.TargetPos,
                            StackedCountToDamageFactor = value.StackedCountToDamageFactor,
                            ApplyTarget = value.ApplyTarget,
                            PropTarget = value.PropTarget?.Copy(),
                            TargetWithoutStatusIds = value.TargetWithoutStatusIds == null
                                ? null : (int[])value.TargetWithoutStatusIds.Clone(),
                            StatusReplacementProperties = FightStatusPropertyModifiers.Copy(
                                value.StatusReplacementProperties),
                            BlessPropertyScales = FightStatusPropertyModifiers.Copy(value.BlessPropertyScales)
                        });
            return result;
        }

        private static List<FightBattleStatusInvoke> CopyInvokes(
            List<FightBattleStatusInvoke> values)
        {
            var result = new List<FightBattleStatusInvoke>();
            if (values == null) return result;
            foreach (FightBattleStatusInvoke value in values)
                if (value != null)
                    result.Add(new FightBattleStatusInvoke
                    {
                        Type = value.Type, Target = value.Target,
                        ChangeCooldown = value.ChangeCooldown, TargetType = value.TargetType,
                        MaxCount = value.MaxCount,
                        CharacterEntityClassIds = value.CharacterEntityClassIds == null ? Array.Empty<int>()
                            : (int[])value.CharacterEntityClassIds.Clone(),
                        CharacterTypes = value.CharacterTypes == null ? Array.Empty<int>()
                            : (int[])value.CharacterTypes.Clone(),
                        Range = value.Range == null ? new List<FightGridPoint>()
                            : new List<FightGridPoint>(value.Range),
                        Statuses = CopyTriggers(value.Statuses),
                        Skills = CopyTriggers(value.Skills)
                    });
            return result;
        }

        private static List<FightPropertyValue> Copy(List<FightPropertyValue> values)
        {
            var result = new List<FightPropertyValue>();
            if (values != null)
                foreach (FightPropertyValue value in values)
                    if (value != null) result.Add(new FightPropertyValue { Id = value.Id, Value = value.Value });
            return result;
        }

        private static List<FightBattleSummonPool> Copy(List<FightBattleSummonPool> values)
        {
            var result = new List<FightBattleSummonPool>();
            if (values != null)
                foreach (FightBattleSummonPool value in values)
                    if (value != null)
                        result.Add(new FightBattleSummonPool
                        {
                            MonsterId = value.MonsterId,
                            MaxSummonCount = value.MaxSummonCount,
                            StatusIds = Copy(value.StatusIds)
                        });
            return result;
        }

        private static List<FightBattleStatusSkillCondition> Copy(
            List<FightBattleStatusSkillCondition> values)
        {
            var result = new List<FightBattleStatusSkillCondition>();
            if (values != null)
                foreach (FightBattleStatusSkillCondition value in values)
                    if (value != null)
                        result.Add(new FightBattleStatusSkillCondition
                        {
                            SkillEntityId = value.SkillEntityId,
                            IsActive = value.IsActive,
                            IsNoMeetSetNegation = value.IsNoMeetSetNegation
                        });
            return result;
        }

        private static List<FightBattleSkillConditionRule> Copy(
            List<FightBattleSkillConditionRule> values)
        {
            var result = new List<FightBattleSkillConditionRule>();
            if (values != null)
                foreach (FightBattleSkillConditionRule value in values)
                    if (value != null)
                        result.Add(new FightBattleSkillConditionRule
                        {
                            ConditionType = value.ConditionType,
                            HpPerValue = value.HpPerValue,
                            Round = value.Round,
                            ContrastiveRelation = value.ContrastiveRelation,
                            RoundTargetType = value.RoundTargetType,
                            SummonId = value.SummonId,
                            Count = value.Count,
                            GlobalRound = value.GlobalRound,
                            DurationRound = value.DurationRound
                        });
            return result;
        }

        private static List<FightBattleStatusPropertyTransition> CopyTransitions(
            List<FightBattleStatusPropertyTransition> values)
        {
            var result = new List<FightBattleStatusPropertyTransition>();
            if (values != null)
                foreach (FightBattleStatusPropertyTransition value in values)
                    if (value != null) result.Add(new FightBattleStatusPropertyTransition
                    {
                        PropertyId = value.PropertyId,
                        TargetType = value.TargetType,
                        TargetPropertyId = value.TargetPropertyId,
                        AdditionPropertyId = value.AdditionPropertyId,
                        FixedAdditionPropertyId = value.FixedAdditionPropertyId
                    });
            return result;
        }

        /// <summary>
        /// Removes statuses configured with <c>RemoveAtRoundTargetDestroy</c> when their round target
        /// no longer exists or is dead. Returns the number of removed statuses.
        /// </summary>
        public static int RemoveDestroyedTargets(IReadOnlyList<FightBattleUnitState> units)
        {
            if (units == null) return 0;
            int removed = 0;
            for (int u = 0; u < units.Count; u++)
            {
                FightBattleUnitState unit = units[u];
                if (unit == null || unit.Statuses == null) continue;
                for (int i = unit.Statuses.Count - 1; i >= 0; i--)
                {
                    FightBattleStatusState status = unit.Statuses[i];
                    if (status == null || !status.RemoveAtRoundTargetDestroy
                        || status.RoundTarget == TargetNone) continue;
                    int targetId = ResolveTargetUnitId(status, units);
                    FightBattleUnitState target = null;
                    for (int t = 0; t < units.Count; t++)
                        if (units[t] != null && units[t].Id == targetId) { target = units[t]; break; }
                    if (target != null && target.Hp > 0 && !target.Ended) continue;
                    End(unit, status);
                    removed++;
                }
            }
            return removed;
        }
    }
}
