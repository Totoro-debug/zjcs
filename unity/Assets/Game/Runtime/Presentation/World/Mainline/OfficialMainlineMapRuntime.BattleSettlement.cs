using System;
using System.Linq;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private BattleSettlement battleSettlement;
        private BattleSettlement Settlement => battleSettlement ??= BattleSettlement.Create(this);

        private class BattleSettlement
        {
            protected readonly OfficialMainlineMapRuntime Host;

            protected BattleSettlement(OfficialMainlineMapRuntime host) => Host = host;

            public static BattleSettlement Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                10 => new OpeningIslandBattleSettlement(host),
                12 => new MountainBattleSettlement(host),
                14 => new DragonBattleSettlement(host),
                _ => new BattleSettlement(host)
            };

            public void DiscardInvalid(int stageId)
            {
                Host.CancelMainlineBattleAssist(stageId);
                Host.ClearActiveBattle();
                RecordStoryOutcome(false);
                Action completed = Host.DestroyBattleSession();
                Host.SaveLocalProgress();
                completed?.Invoke();
            }

            public void Complete(Map10RuntimeEntity entity, int stageId, FightBattleOutcome outcome,
                bool forceWin, Action callback, bool finishAssist)
            {
                bool storyBattle = callback != null;
                bool won = forceWin || outcome != null && outcome.Won;
                RecordStoryOutcome(won);
                if (won && !storyBattle && RecordsMapClear && !Host.SettleMainlineMonsterVictory(entity, stageId))
                    return;
                if (!SettleSpecialStage(entity, stageId, won)) return;
                Host.stamina.FinishStaminaBattle(entity, won);
                RecordBattleResult(entity, stageId, outcome, won);

                bool cleared = IsCleared(won, storyBattle);
                if (cleared && entity != null && RecordsMapClear)
                    RecordMapClear(entity, stageId, won);

                if (finishAssist) Host.FinishMainlineBattleAssist(stageId);
                Host.ClearActiveBattle();
                Action completed = Host.DestroyBattleSession();
                Host.SaveLocalProgress();
                if (!cleared) Host.hud.ShowOfficialNotice("战斗失败");
                (completed ?? callback)?.Invoke();
            }

            protected virtual bool RecordsMapClear => true;
            protected virtual bool IsCleared(bool won, bool storyBattle) => won;
            protected virtual void RecordStoryOutcome(bool won) { }
            protected virtual bool SettleSpecialStage(Map10RuntimeEntity entity, int stageId, bool won) => true;
            protected virtual void AfterStageWin(Map10RuntimeEntity entity, int stageId) { }

            protected virtual string StageWinReceipt(Map10RuntimeEntity entity, int stageId) =>
                Host.MapReceiptPrefix + Host.slotId + ":stage-win:" + stageId + ":" + Host.localSave.battleResults.Length;

            private void RecordBattleResult(Map10RuntimeEntity entity, int stageId, FightBattleOutcome outcome, bool won)
            {
                Host.storyBattleResultWait?.OnResult(stageId, won);
                if (entity == null) return;
                Host.localSave.battleResults = (Host.localSave.battleResults ?? Array.Empty<Map10RuntimeBattleResult>())
                    .Append(new Map10RuntimeBattleResult
                    {
                        placementId = entity.PlacementId,
                        stageId = stageId,
                        reason = outcome?.Reason ?? 0,
                        won = won,
                        round = outcome?.Round ?? 0,
                        playerHp = outcome?.PlayerHp ?? 0,
                        enemyHp = outcome?.EnemyHp ?? 0
                    }).ToArray();
            }

            private void RecordMapClear(Map10RuntimeEntity entity, int stageId, bool won)
            {
                var save = Host.localSave;
                string receipt = Host.MapReceiptPrefix + Host.slotId + ":battle:" + entity.PlacementId + ":" + stageId
                    + ":" + save.battleResults.Length;
                if (!save.receipts.Contains(receipt))
                {
                    ProgressionResult recorded = Host.progressionSave.RecordMapBattle(Host.mapClassId, entity.Region, 0, receipt);
                    if (recorded.Status == ProgressionResultStatus.InvalidState)
                        throw new InvalidOperationException(recorded.Message);
                    save.receipts = save.receipts.Append(receipt).ToArray();
                }
                if (won)
                {
                    ProgressionResult win = Host.progressionSave.RecordStageWin(stageId, StageWinReceipt(entity, stageId));
                    if (win.Status == ProgressionResultStatus.InvalidState)
                        throw new InvalidOperationException(win.Message);
                    AfterStageWin(entity, stageId);
                }

                bool oneTimeStage = !Host.stages.TryGetValue(stageId, out Map10RuntimeStage stage)
                    || stage.Repeat >= 0 || entity.PeriodicityGroupIds.Length > 0;
                if (entity.EntityClassId == 6620)
                {
                    entity.State = 1;
                    Host.entityView.SetEntityState(entity.PlacementId, 1);
                    Host.statues.witchSpawnPending = null;
                }
                else if (oneTimeStage && !OfficialMainlineStaminaModule.IsStaminaPoint(entity))
                {
                    if (!save.completedStages.Contains(stageId))
                        save.completedStages = save.completedStages.Append(stageId).ToArray();
                    foreach (int groupId in entity.PeriodicityGroupIds)
                        if (!save.completedPeriodicityGroups.Contains(groupId))
                            save.completedPeriodicityGroups = save.completedPeriodicityGroups.Append(groupId).ToArray();
                    Host.CompleteEntity(entity);
                }
            }
        }

        private sealed class OpeningIslandBattleSettlement : BattleSettlement
        {
            public OpeningIslandBattleSettlement(OfficialMainlineMapRuntime host) : base(host) { }

            protected override bool IsCleared(bool won, bool storyBattle) => won || storyBattle;
        }

        private sealed class MountainBattleSettlement : BattleSettlement
        {
            public MountainBattleSettlement(OfficialMainlineMapRuntime host) : base(host) { }

            protected override bool SettleSpecialStage(Map10RuntimeEntity entity, int stageId, bool won) =>
                Host.SettleMap12MountLiftBattle(entity, stageId, won)
                && Host.SettleMap12SteleBattle(entity, stageId, won);

            protected override string StageWinReceipt(Map10RuntimeEntity entity, int stageId) =>
                Host.FindMap12Stele(entity) != null
                    ? OfficialMap12SteleCatalog.WinReceipt(entity.PlacementId)
                    : base.StageWinReceipt(entity, stageId);

            protected override void AfterStageWin(Map10RuntimeEntity entity, int stageId)
            {
                if (entity.PlacementId != 8101 || entity.ChangeMapClassId != 13) return;
                string receipt = Host.MapReceiptPrefix + Host.slotId + ":map-active:" + entity.PlacementId + ":" + stageId;
                ProgressionResult activated = Host.progressionSave.ApplyMapActivationResult(entity.ChangeMapClassId, true, receipt);
                if (activated.Status == ProgressionResultStatus.InvalidState)
                    throw new InvalidOperationException(activated.Message);
            }
        }

        private sealed class DragonBattleSettlement : BattleSettlement
        {
            public DragonBattleSettlement(OfficialMainlineMapRuntime host) : base(host) { }

            protected override bool RecordsMapClear => !Host.map14StoryStageBattle;

            protected override void RecordStoryOutcome(bool won)
            {
                if (Host.map14StoryStageBattle) Host.map14StoryStageWon = won;
            }
        }
    }
}
