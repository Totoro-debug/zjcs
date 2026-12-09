using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World;
using Zjcs.Offline.World.Map13Navigation;
using Zjcs.Official.World;
using Zjcs.Offline.Progression;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private MapPuzzleRule[] puzzleRules;
        private OfficialMainlinePuzzleModule puzzleModule;

        private void InitializePuzzles()
        {
            // A recovered payment can write the map before the avatar is placed.
            navigation.currentGrid = new MapGridPoint(localSave.gridX, localSave.gridY);
            puzzleModule = OfficialMainlinePuzzleModule.Create(this);
            puzzleModule.Initialize();
        }

        private class OfficialMainlinePuzzleModule : OfficialMainlineModule
        {
            private HashSet<int> entityIds;
            private bool mutationActive;
            public bool RegionProgressPending { get; private set; }
            private float regionProgressRetryAt;

            protected OfficialMainlinePuzzleModule(OfficialMainlineMapRuntime host) : base(host) { }

            public static OfficialMainlinePuzzleModule Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                12 => new MountainPuzzleModule(host),
                13 => new MarshPuzzleModule(host),
                _ => new OfficialMainlinePuzzleModule(host)
            };

            public OfflineMapPuzzleSession RulesSession { get; private set; }
            public virtual bool UsesConfiguredInteractionRange => false;

            public void CaptureSave(Map10LocalSave save, Action captureVisibility)
            {
                if (RulesSession != null) save.puzzleStates = RulesSession.Save();
                captureVisibility();
                CaptureAdditionalState(save);
            }

            protected virtual void CaptureAdditionalState(Map10LocalSave save) { }

            public void Initialize()
            {
                if (!host.MapProfile.HasStaticMapPuzzles) return;
                entityIds = MainlineMapEntityRestore.SelectPuzzles(host.mapClassId, host.puzzleRules,
                    new HashSet<int>(host.mapEntities.Keys));
                RestoreSession(host.localSave.puzzleStates);
                if (UsesConfiguredInteractionRange) host.entityView.ContainsGridInput = ContainsGridInput;
                RecoverPuzzleOperation();
                SynchronizePuzzleEntities();
            }

            private bool ContainsGridInput(int id, Vector2 position)
            {
                OfficialMapNavigationView.WorldToGrid(host.session.Definition.Navigation,
                    new OfficialMapVector3 { X = position.x, Y = position.y }, out int x, out int y);
                return RulesSession.Contains(id) && RulesSession.ContainsClickableBody(id, new MapGridPoint(x, y));
            }

            private void RestoreSession(MapPuzzleEntityState[] saved) =>
                RulesSession = MainlineMapEntityRestore.OpenPuzzles(host.puzzleRules, saved,
                    host.mapEntities, () => host.localSave);

            public bool Contains(int id) => RulesSession != null && RulesSession.Contains(id);
            public bool HasOverlapDetector(int id) =>
                Contains(id) && host.puzzleRules.First(value => value.PlacementId == id).HasOverlapDetector;

            public bool IsSpawned(Map10RuntimeEntity entity) => RulesSession != null && entityIds.Contains(entity.PlacementId)
                ? RulesSession.IsSpawned(entity.PlacementId) : entity.Active;

            public IReadOnlyList<OfficialStageInteractionOffset> InteractionRange(int id) =>
                Contains(id) ? RulesSession.InteractionRange(id)
                    : host.puzzleRules?.FirstOrDefault(value => value.PlacementId == id)?.Stage?.InteractiveRange;

            public virtual bool HasInteractionRangeOverride(Map10RuntimeEntity entity, MapGridPoint point) => false;
            public virtual List<MapGridPoint> FindPath(OfficialMapPathRequest request) => host.session.FindPath(request);
            public virtual bool IsGridFit(MapGridPoint point) => host.session.Movement.IsFit(point);
            public virtual Map13WaterState WaterState(int id) => null;

            public bool TryUseStageSwitch(Map10RuntimeEntity entity)
            {
                if (RulesSession == null || entity.EntityClassId != 6503) return false;
                if (RulesSession.InteractionEnabled(entity.PlacementId))
                    SavePuzzleMutation(() =>
                    {
                        RulesSession.RunStage(entity.PlacementId, 0);
                        SynchronizePuzzleEntities();
                    });
                return true;
            }

            public bool MovePlayer(MapGridPoint point)
            {
                return SavePuzzleMutation(() => MoveAndSynchronize(point));
            }

            public bool TransferPlayer(MapGridPoint point) =>
                SavePuzzleMutation(() => host.navigation.SetAvatarPosition(point));

            private void MoveAndSynchronize(MapGridPoint point)
            {
                MapGridPoint previous = host.navigation.currentGrid;
                host.navigation.currentGrid = point;
                host.RecordStoryRegionPosition(previous, point);
                if (RulesSession == null) return;
                RulesSession.CharacterMoved(point, previous);
                SynchronizePuzzleEntities();
            }

            public bool ProcessPuzzleTerminalAction(int actionType)
            {
                if (host.storyContextEntity == null || RulesSession == null
                    || !RulesSession.Contains(host.storyContextEntity.PlacementId)
                    || (host.storyContextEntity.EntityClassId != 6501 && host.storyContextEntity.EntityClassId != 6502)
                    || actionType < 0 || actionType > (host.storyContextEntity.EntityClassId == 6501 ? 1 : 0)
                    || RulesSession.State(host.storyContextEntity.PlacementId) != 0) return false;

                if (host.localSave.hasPendingPuzzleOperation) return SavePuzzleMutation(ApplyPendingPuzzleOperation);

                int id = host.storyContextEntity.PlacementId;
                if (actionType == 1)
                {
                    return SavePuzzleMutation(() =>
                    {
                        RulesSession.RunStage(id, 1);
                        ResetAdditionalState(id);
                        SynchronizePuzzleEntities();
                        AfterTerminalReset(id);
                    });
                }
                if (host.StoryItemCount(325) < 1) return false;

                // The map intent is durable before inventory changes. The inventory
                // receipt lets a cold load finish the same solve after an interruption.
                var operation = new Map11PendingPuzzleOperation
                {
                    placementId = id, subStateIndex = 0,
                    inventoryReceipt = host.MapReceiptPrefix + host.slotId + ":puzzle:" + id + ":" + Guid.NewGuid().ToString("N")
                };
                if (!SavePuzzleMutation(() =>
                {
                    host.localSave.pendingPuzzleOperation = operation;
                    host.localSave.hasPendingPuzzleOperation = true;
                })) return false;
                ProgressionResult result;
                try
                {
                    result = host.progressionSave.ApplyInventoryTransaction(operation.inventoryReceipt, save =>
                    {
                        if (!OfflineInventoryOperations.Consume(save.Player, 325, 1,
                            DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                            throw new InvalidOperationException("The confirmed puzzle ticket could not be consumed.");
                    });
                }
                catch (Exception error) when (error is IOException || error is UnauthorizedAccessException)
                {
                    SavePuzzleMutation(ClearPendingPuzzleOperation);
                    host.hud.ShowOfficialNotice("保存失败，请稍后重试");
                    return false;
                }
                if (result.Status != ProgressionResultStatus.Applied && result.Status != ProgressionResultStatus.Unchanged)
                {
                    SavePuzzleMutation(ClearPendingPuzzleOperation);
                    return false;
                }
                return SavePuzzleMutation(ApplyPendingPuzzleOperation);
            }

            private void RecoverPuzzleOperation()
            {
                if (!host.localSave.hasPendingPuzzleOperation) return;
                SavePuzzleMutation(ApplyPendingPuzzleOperation);
            }

            private void ClearPendingPuzzleOperation()
            {
                host.localSave.pendingPuzzleOperation = null;
                host.localSave.hasPendingPuzzleOperation = false;
            }

            private void ApplyPendingPuzzleOperation()
            {
                Map11PendingPuzzleOperation operation = host.localSave.pendingPuzzleOperation;
                if (!host.localSave.hasPendingPuzzleOperation) return;
                if (operation == null || !RulesSession.Contains(operation.placementId) || operation.subStateIndex != 0
                    || !host.puzzleRules.Any(value => value.PlacementId == operation.placementId
                        && (value.TerminalPuzzleType > 0 || value.TerminalLockIds.Length > 0))
                    || string.IsNullOrWhiteSpace(operation.inventoryReceipt))
                    throw new InvalidDataException("The saved puzzle operation is invalid.");
                if (host.progressionSave.Save.Player.AppliedInventoryEventIds.Contains(operation.inventoryReceipt))
                {
                    RulesSession.RunStage(operation.placementId, operation.subStateIndex);
                    OpenPaidTerminal(operation.placementId);
                }
                ClearPendingPuzzleOperation();
                SynchronizePuzzleEntities();
            }

            protected void SynchronizePuzzleEntities()
            {
                bool changed = MainlineMapEntityRestore.RestorePuzzleEntities(RulesSession, entityIds, host.mapEntities,
                    RestoresEntityPositions, PublishEntityPosition);
                if (changed)
                {
                    host.regions.RefreshRegionProgress(!mutationActive);
                    if (mutationActive) RegionProgressPending = true;
                }
                host.RefreshEntityActivity();
            }

            protected bool SavePuzzleMutation(Action mutation)
            {
                if (host.mapGridVisibility != null) host.localSave.exploredEntityPlacements = host.mapGridVisibility.ExploredEntityIds;
                string before = JsonUtility.ToJson(host.localSave);
                MapPuzzleEntityState[] states = RulesSession?.Save();
                Action restoreAdditionalState = CaptureAdditionalStateRollback();
                MapGridPoint player = host.navigation.currentGrid;
                MapGridPoint? storyPrevious = host.storyRegionPreviousGrid;
                bool storyMoved = host.storyRegionIsMove;
                byte[] visibilityBefore = host.mapGridVisibility?.Snapshot();
                bool progressPendingBefore = RegionProgressPending;
                mutationActive = true;
                try { mutation(); host.SaveLocalProgress(); }
                catch (Exception error) when (error is IOException || error is UnauthorizedAccessException)
                {
                    host.localSave = JsonUtility.FromJson<Map10LocalSave>(before);
                    if (states != null) RestoreSession(states);
                    restoreAdditionalState?.Invoke();
                    host.navigation.SetAvatarPosition(player);
                    host.storyRegionPreviousGrid = storyPrevious;
                    host.storyRegionIsMove = storyMoved;
                    if (RulesSession != null) SynchronizePuzzleEntities();
                    if (visibilityBefore != null) host.RestoreMapVisibility(visibilityBefore);
                    RegionProgressPending = progressPendingBefore;
                    if (host.hud.ui != null) host.hud.ShowOfficialNotice("保存失败，请稍后重试");
                    return false;
                }
                finally { mutationActive = false; }
                FlushRegionProgress();
                return true;
            }

            public void FlushRegionProgress()
            {
                if (!RegionProgressPending || mutationActive
                    || Time.unscaledTime < regionProgressRetryAt) return;
                try
                {
                    // The map is authoritative. Never publish derived completion
                    // before its entity states and player position are durable.
                    host.regions.RefreshRegionProgress();
                    RegionProgressPending = false;
                }
                catch (Exception error) when (error is IOException || error is UnauthorizedAccessException)
                {
                    // Keep the committed puzzle. A retry or cold load rebuilds the
                    // profile's monotonic region totals from those saved states.
                    regionProgressRetryAt = Time.unscaledTime + 2f;
                    if (host.hud.ui != null) host.hud.ShowOfficialNotice("保存失败，请稍后重试");
                }
            }

            public virtual bool TryPush(Map10RuntimeEntity entity) => false;
            public virtual void SynchronizeGround() { }
            protected virtual bool RestoresEntityPositions => false;
            private void PublishEntityPosition(Map10RuntimeEntity entity, MapGridPoint position) =>
                host.entitiesModule.PublishPosition(entity, position);
            protected virtual void ResetAdditionalState(int id) { }
            protected virtual void AfterTerminalReset(int id) { }
            protected virtual void OpenPaidTerminal(int id) { }
            protected virtual Action CaptureAdditionalStateRollback() => null;

            protected bool OwnsEntity(int id) => entityIds.Contains(id);
        }

        private sealed class MountainPuzzleModule : OfficialMainlinePuzzleModule
        {
            public MountainPuzzleModule(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool UsesConfiguredInteractionRange => true;

            public override bool TryPush(Map10RuntimeEntity entity)
            {
                if (!OwnsEntity(entity.PlacementId)
                    || !host.puzzleRules.First(value => value.PlacementId == entity.PlacementId).HasPushResult)
                    return false;
                SavePuzzleMutation(() =>
                {
                    if (!RulesSession.TryPush(entity.PlacementId, host.navigation.currentGrid,
                        host.session.Definition.Navigation, out MapGridPoint after)) return;
                    host.navigation.SetAvatarPosition(after);
                    SynchronizePuzzleEntities();
                });
                return true;
            }

            protected override bool RestoresEntityPositions => true;

            protected override void AfterTerminalReset(int id)
            {
                MapGridPoint terminal = host.mapEntities[id].Grid;
                MapGridPoint[] offsets = { new MapGridPoint(0, -1), new MapGridPoint(-1, 0),
                    new MapGridPoint(0, 1), new MapGridPoint(1, 0) };
                MapGridPoint[] candidates = offsets.Select(value => terminal + value)
                    .Where(host.session.Movement.IsFit).OrderBy(value => Math.Abs(value.X - host.navigation.currentGrid.X)
                        + Math.Abs(value.Y - host.navigation.currentGrid.Y)).ToArray();
                if (candidates.Length == 0)
                    throw new InvalidDataException("Puzzle terminal has no adjacent standable cell: " + id);
                host.navigation.SetAvatarPosition(candidates[0]);
            }

            public override void SynchronizeGround()
            {
                if (RulesSession == null) return;
                foreach (MapPuzzleRule rule in host.puzzleRules.Where(value => !OwnsEntity(value.PlacementId)))
                {
                    Map10RuntimeEntity entity = host.mapEntities[rule.PlacementId];
                    RulesSession.SynchronizeExternalEntity(rule.PlacementId, entity.State,
                        host.entityView.FindEntityObject(rule.PlacementId).activeSelf, entity.Grid);
                }
                host.session.SetMovement(RulesSession.CreateGround(host.session.Definition.Navigation,
                    host.session.Definition.CharacterMover.MoveMask));
            }
        }

        private sealed class MarshPuzzleModule : OfficialMainlinePuzzleModule
        {
            public MarshPuzzleModule(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool UsesConfiguredInteractionRange => true;

            public override bool HasInteractionRangeOverride(Map10RuntimeEntity entity, MapGridPoint point) =>
                host.HasStoryInteractionRangeOverride(entity, point);

            public override List<MapGridPoint> FindPath(OfficialMapPathRequest request) =>
                host.Map13WaterNavigation.FindPlayerPath(request);

            public override bool IsGridFit(MapGridPoint point) =>
                host.Map13WaterNavigation.CreateGround(host.session.Definition.CharacterMover.MoveMask).IsFit(point);

            public override Map13WaterState WaterState(int id)
            {
                var water = host.map13NavigationSession?.Water;
                return water != null && water.PlacementIds.Contains(id) ? water.State(id) : null;
            }

            protected override void CaptureAdditionalState(Map10LocalSave save)
            {
                if (host.map13NavigationSession != null)
                    save.map13WaterStates = host.map13NavigationSession.Water.Save();
            }

            protected override void ResetAdditionalState(int id) => host.Map13WaterNavigation.Water.ResetTerminal(id);
            protected override void OpenPaidTerminal(int id) => host.Map13WaterNavigation.Water.OpenPaidTerminalRoads(id);
            protected override Action CaptureAdditionalStateRollback()
            {
                Map13WaterState[] saved = host.Map13WaterNavigation.Water.Save();
                return () => host.map13NavigationSession = Map13NavigationAssets.LoadDefault().Open(saved);
            }
        }
    }
}
