using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Zjcs.Offline.Equipment;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Skills;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.Character;
using Zjcs.Presentation.Commerce;
using Zjcs.Presentation.OfflineWorld;
using Zjcs.Official.World;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class OfficialMainlineNavigationModule
        {
            // Desktop adapters may supply a screen-space press. All sources pass
            // through UI occlusion, official entity picking and the same pathfinder.
            public Func<Vector2?> PointerPressProvider { private get; set; }
            public event Action MoveClickSucceeded;
            public event Action EntityClickSucceeded;

            public void ProcessMapPointerPress(bool blocked)
            {
                Vector2? press = PointerPressProvider != null ? PointerPressProvider()
                    : Input.GetMouseButtonDown(0) ? (Vector2?)Input.mousePosition : null;
                if (!press.HasValue || blocked) return;
                if (EventSystem.current != null)
                {
                    if (PointerPressProvider == null && EventSystem.current.IsPointerOverGameObject()) return;
                    if (PointerPressProvider != null)
                    {
                        var hits = new List<RaycastResult>();
                        EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = press.Value }, hits);
                        if (hits.Count > 0) return;
                    }
                }
                if (storyMovementLocked || host.storyRunning && !host.storyWaitingForMapClick) return;
                if (host.entityView == null || !host.entityView.TrySelectScreenPosition(press.Value))
                    TryMoveToPointer(press.Value);
            }

            public void LockPlayerMovementForStory() => storyMovementLocked = true;

            public void UnlockPlayerMovementForStory() => storyMovementLocked = false;

            private void TryMoveToPointer(Vector2 pointer)
            {
                if (host.battleController != null) return;
                if (!host.mapGridProjection.TryScreenToWorld(host.worldCamera, pointer, out Vector3 world)) return;
                Vector2Int cell = host.mapGridProjection.WorldToGrid(world);
                if (TryStartMovement(new MapGridPoint(cell.x, cell.y), null)) MoveClickSucceeded?.Invoke();
            }

            public void OnEntitySelected(OfficialMap10EntityInfo entity)
            {
                if (entity == null || entity.Grid == null || entity.Grid.Length != 2 || host.battleController != null)
                    return;
                if (!host.mapEntities.TryGetValue(entity.PlacementId, out Map10RuntimeEntity record)) return;
                TryInteractEntity(record);
            }

            public bool TryInteractEntity(Map10RuntimeEntity record)
            {
                if (host.battleController != null) return false;
                if (host.puzzleModule.HasOverlapDetector(record.PlacementId))
                {
                    bool accepted = StartMovement(record.Grid, null);
                    if (accepted) host.tracking?.NotifyEntityClick(record.PlacementId);
                    return accepted;
                }
                if (host.MapProfile.HasNativeUi && record.TypeId == 202 && host.statues.IsGoddessActivated(record))
                {
                    host.tracking?.NotifyEntityClick(record.PlacementId);
                    host.statues.ShowGoddessDialog(record);
                    EntityClickSucceeded?.Invoke();
                    return true;
                }
                if (!TryStartMovement(record.Grid, record)) return false;
                host.tracking?.NotifyEntityClick(record.PlacementId);
                EntityClickSucceeded?.Invoke();
                return true;
            }

            public void ClickLogicalGrid(MapGridPoint target)
            {
                bool previousStoryTransfer = storyTransferActive;
                storyTransferActive = true;
                try
                {
                    Vector3 screen = host.worldCamera.WorldToScreenPoint(GridToWorld(target));
                    if (host.entityView == null || !host.entityView.TrySelectScreenPosition(new Vector2(screen.x, screen.y)))
                    {
                        if (TryStartMovement(target, null)) MoveClickSucceeded?.Invoke();
                    }
                }
                finally
                {
                    if (movementPath == null) storyTransferActive = previousStoryTransfer;
                }
            }

            public bool StartMovement(MapGridPoint target, Map10RuntimeEntity interact)
                => TryStartMovement(target, interact);

            private bool TryStartMovement(MapGridPoint target, Map10RuntimeEntity interact)
            {
                if (host.battleController != null) return false;
                if (interact != null && !CanTrackEntity(interact)) return false;
                // Finish the current segment when replacing a route. Starting
                // from its predicted cell preserves continuous movement.
                MapGridPoint start = movementPath != null && movementIndex < movementPath.Count
                    ? movementPath[movementIndex] : currentGrid;
                Func<MapGridPoint, bool> canInteract = interact == null ? null
                    : point => InOriginalInteractionRange(interact, point);
                if (movementPath == null && canInteract != null && canInteract(currentGrid))
                {
                    pendingInteraction = null;
                    host.Interact(interact);
                    return true;
                }
                List<MapGridPoint> path = canInteract != null && canInteract(start)
                    ? new List<MapGridPoint> { start } : FindTravelPath(start, target, canInteract, interact);
                if (path == null) return false;
                if (path.Count == 0 || path.Count == 1 && path[0].Equals(start))
                {
                    bool arrived = canInteract != null ? canInteract(start) : start.Equals(target);
                    if (!arrived) return false;
                    if (!start.Equals(currentGrid)) path = new List<MapGridPoint> { start };
                    else
                    {
                        Action complete = movementCompletion;
                        movementCompletion = null;
                        if (canInteract != null) host.Interact(interact);
                        complete?.Invoke();
                        return true;
                    }
                }
                if (movementPath != null) movementCompletion = null;
                pendingInteraction = interact;
                movementTarget = target;
                interactionTargetGrid = interact?.Grid ?? target;
                movementPath = path;
                movementIndex = path[0].Equals(currentGrid) ? 1 : 0;
                segmentChecked = false;
                if (movementIndex >= movementPath.Count) FinishMovement();
                return true;
            }

            public void StartStoryInteraction(Map10RuntimeEntity interact, System.Action complete)
            {
                if (interact == null)
                {
                    complete?.Invoke();
                    return;
                }
                bool completed = false;
                System.Action wrapped = () =>
                {
                    completed = true;
                    complete?.Invoke();
                };
                movementCompletion = wrapped;
                StartMovement(interact.Grid, interact);
                // StartMovement invokes Interact synchronously when the player is already
                // in the original range, and leaves no path for FinishMovement to call.
                if (!completed && movementPath == null)
                {
                    movementCompletion = null;
                    // A missing local path is the same terminal boundary as the
                    // server's failed movement request; the story must not remain hung.
                    wrapped();
                }
            }

            public void StopMovement()
            {
                movementPath = null;
                movementIndex = 0;
                pendingInteraction = null;
                movementCompletion = null;
                storyTransferActive = false;
                segmentChecked = false;
                if (host.avatar != null && host.mapRoot != null) host.avatar.transform.position = GridToWorld(currentGrid);
            }

            private static readonly IReadOnlyList<MapGridPoint> SingleCellBody =
                Array.AsReadOnly(new[] { new MapGridPoint(0, 0) });

            public List<MapGridPoint> FindPath(MapGridPoint start, MapGridPoint target,
                bool preciseTarget = true, int preferDistance = 0, Func<MapGridPoint, bool> canEnd = null)
            {
                // Puzzle maps retain their water/box overlays; other maps use
                // the same live original mover as the character and map root.
                if (host.mainlineSharedWorld?.IsReady == true && host.mapClassId != 12 && host.mapClassId != 13)
                    return host.mainlineSharedWorld.FindCharacterPath(start.X, start.Y, target.X, target.Y,
                        canEnd == null ? null : (Func<int, int, bool>)((x, y) => canEnd(new MapGridPoint(x, y))),
                        preferDistance, preciseTarget)?.Select(point => new MapGridPoint(point[0], point[1])).ToList();
                return FindGridPath(host.puzzleModule.FindPath, start, target, preciseTarget, preferDistance, canEnd);
            }

            public List<MapGridPoint> FindTravelPath(MapGridPoint start, MapGridPoint target,
                Func<MapGridPoint, bool> canEnd = null, Map10RuntimeEntity interact = null)
            {
                var walk = FindPath(start,target,true,0,canEnd);
                return host.tracking == null ? walk : host.tracking.ChooseRoute(start,target,walk,canEnd,interact);
            }

            private static List<MapGridPoint> FindGridPath(Func<OfficialMapPathRequest, List<MapGridPoint>> find,
                MapGridPoint start, MapGridPoint target, bool preciseTarget = true, int preferDistance = 0,
                Func<MapGridPoint, bool> canEnd = null)
            {
                return find(new OfficialMapPathRequest
                {
                    Start = start,
                    End = target,
                    PreciseTarget = preciseTarget,
                    BodyOffsets = SingleCellBody,
                    PreferDistance = preferDistance,
                    CanEnd = canEnd
                });
            }

            public MapGridPoint FindAdjacentStoryGrid()
            {
                MapGridPoint[] offsets =
                {
                    new MapGridPoint(0, 1), new MapGridPoint(1, 0),
                    new MapGridPoint(0, -1), new MapGridPoint(-1, 0)
                };
                foreach (var offset in offsets)
                {
                    var candidate = currentGrid + offset;
                    var path = FindGridPath(host.session.FindPath, currentGrid, candidate);
                    if (path != null && path.Count > 0) return candidate;
                }
                throw new InvalidOperationException($"Map{host.mapClassId} has no free adjacent cell for the official story NPC.");
            }

            public void StartStoryTransfer(Map10RuntimeEntity target, int direction, Action complete)
            {
                if (target == null || movementPath != null || host.battleController != null)
                {
                    complete?.Invoke();
                    return;
                }
                MapGridPoint destination = target.Grid;
                List<MapGridPoint> path;
                if (currentGrid.Equals(destination))
                {
                    MapGridPoint[] directions =
                    {
                        new MapGridPoint(0, -1), new MapGridPoint(-1, 0),
                        new MapGridPoint(0, 1), new MapGridPoint(1, 0)
                    };
                    MapGridPoint? adjacent = directions.Select(offset => destination + offset)
                        .Where(host.puzzleModule.IsGridFit).Select(point => (MapGridPoint?)point).FirstOrDefault();
                    if (!adjacent.HasValue)
                    {
                        complete?.Invoke();
                        return;
                    }
                    path = new List<MapGridPoint> { currentGrid, adjacent.Value };
                }
                else path = FindPath(currentGrid, destination, preferDistance: 1);
                if (path == null || path.Count < 2)
                {
                    complete?.Invoke();
                    return;
                }
                Vector3 scale = host.avatar.transform.localScale;
                scale.x = Mathf.Abs(scale.x) * (direction == 1 ? -1f : 1f);
                host.avatar.transform.localScale = scale;
                movementPath = path;
                movementIndex = path[0].Equals(currentGrid) ? 1 : 0;
                movementCompletion = complete;
                movementTarget = destination;
                storyTransferActive = true;
                segmentChecked = false;
                if (movementIndex >= movementPath.Count) FinishMovement();
            }

            public void AdvanceMovement(float deltaTime)
            {
                if (movementPath == null || movementIndex >= movementPath.Count)
                {
                    FinishMovement();
                    return;
                }
                if (!segmentChecked)
                {
                    if (pendingInteraction != null && !CanTrackEntity(pendingInteraction))
                    {
                        StopMovement();
                        return;
                    }
                    MapGridPoint next = movementPath[movementIndex];
                    if (Math.Abs(next.X-currentGrid.X)+Math.Abs(next.Y-currentGrid.Y) > 1 && host.tracking != null)
                    {
                        var selected = pendingInteraction;
                        var destination = selected?.Grid ?? movementTarget;
                        var complete = movementCompletion;
                        bool storyTransfer = storyTransferActive;
                        if (!host.tracking.TransferAt(next)) { StopMovement(); return; }
                        movementCompletion = complete; storyTransferActive = storyTransfer;
                        if (!TryStartMovement(destination, selected)) StopMovement();
                        return;
                    }
                    var step = FindPath(currentGrid, next);
                    bool changed = pendingInteraction != null && !pendingInteraction.Grid.Equals(interactionTargetGrid);
                    if (changed || step == null || step.Count != 2 || !step[1].Equals(next))
                    {
                        Map10RuntimeEntity selected = pendingInteraction;
                        MapGridPoint destination = selected?.Grid ?? movementTarget;
                        Action complete = movementCompletion;
                        bool storyTransfer = storyTransferActive;
                        StopMovement();
                        movementCompletion = complete;
                        storyTransferActive = storyTransfer;
                        if (!TryStartMovement(destination, selected)) StopMovement();
                        return;
                    }
                    segmentChecked = true;
                }
                MapGridPoint point = movementPath[movementIndex];
                Vector3 target = GridToWorld(point);
                host.avatar.transform.position = Vector3.MoveTowards(host.avatar.transform.position, target,
                    MovementSpeed * deltaTime);
                if (Vector2.Distance(host.avatar.transform.position, target) < 0.025f)
                {
                    if (!host.puzzleModule.MovePlayer(point))
                    {
                        StopMovement();
                        return;
                    }
                    movementIndex++;
                    segmentChecked = false;
                    if (movementIndex >= movementPath.Count) FinishMovement();
                }
            }

            private void FinishMovement()
            {
                if (movementPath == null) return;
                if (pendingInteraction != null && CanTrackEntity(pendingInteraction)
                    && !pendingInteraction.Grid.Equals(interactionTargetGrid)
                    && !InOriginalInteractionRange(pendingInteraction, currentGrid))
                {
                    var movedTarget = pendingInteraction;
                    movementPath = null;
                    if (!TryStartMovement(movedTarget.Grid, movedTarget)) StopMovement();
                    return;
                }
                movementPath = null;
                movementIndex = 0;
                segmentChecked = false;
                Map10RuntimeEntity selected = pendingInteraction;
                pendingInteraction = null;
                Action complete = movementCompletion;
                movementCompletion = null;
                storyTransferActive = false;
                if (selected != null && CanTrackEntity(selected) && InOriginalInteractionRange(selected, currentGrid))
                    host.Interact(selected);
                complete?.Invoke();
            }

            private bool CanTrackEntity(Map10RuntimeEntity entity) =>
                host.ReadLiveEntityPresentation(host.CreateEntityPresentation(), entity, out _).Active;

            private bool InOriginalInteractionRange(Map10RuntimeEntity entity, MapGridPoint point)
            {
                if (host.puzzleModule.HasInteractionRangeOverride(entity, point)) return true;
                if (entity.PlacementId < 1000000000 && host.mainlineSharedWorld?.IsReady == true && host.mapClassId != 12 && host.mapClassId != 13)
                    return host.mainlineSharedWorld.IsInStageInteractionRange(entity.PlacementId, point.X, point.Y);
                // WorldStageComponent.InInteractiveRange uses the configured offsets from GridTransform.Pos.
                var range = entity.PlacementId >= 1000000000 ? host.exploration.InteractionRange(entity)
                    : host.puzzleModule.InteractionRange(entity.PlacementId);
                return range != null && range.Any(offset =>
                    point.X == entity.Grid.X + offset.X && point.Y == entity.Grid.Y + offset.Y);
            }
            public bool CanInteractAt(Map10RuntimeEntity entity, MapGridPoint point) => InOriginalInteractionRange(entity, point);

            public void RestoreEntry()
            {
                var target = new MapGridPoint(host.localSave.gridX, host.localSave.gridY);
                if (host.localSaveCreated && host.MapProfile.DefaultEntryPlacementId > 0)
                {
                    int entryId = host.GetDefaultEntryId();
                    if (!host.mapEntities.TryGetValue(entryId, out var entry))
                        throw new InvalidDataException($"Official Map{host.mapClassId} default entry placement is missing: {entryId}");
                    target = entry.Grid;
                }
                SetAvatarPosition(target);
            }

            public void RestoreSavedPosition() =>
                SetAvatarPosition(new MapGridPoint(host.localSave.gridX, host.localSave.gridY));

            public void TransferToStandableGrid(MapGridPoint destination)
                => TryTransferToStandableGrid(destination);

            public bool TryTransferToStandableGrid(MapGridPoint destination)
            {
                // The local transfer receives a placement ID. Ties use row
                // order and then column order across the map movement grid.
                var movement = host.session.Movement;
                var target = destination;
                if (!movement.IsFit(destination))
                {
                    var ground = host.session.Definition.Navigation;
                    long nearest = long.MaxValue;
                    for (int y = 0; y < ground.Height; y++)
                    for (int x = 0; x < ground.Width; x++)
                    {
                        long dx = x - (long)destination.X;
                        long dy = y - (long)destination.Y;
                        long distance = dx * dx + dy * dy;
                        var point = new MapGridPoint(x, y);
                        if (distance >= nearest || !movement.IsFit(point)) continue;
                        target = point;
                        nearest = distance;
                    }
                    if (nearest == long.MaxValue)
                        throw new InvalidDataException($"Map{host.mapClassId} has no standable transfer destination.");
                }
                StopMovement();
                return host.puzzleModule.TransferPlayer(target);
            }

            public void SetAvatarPosition(MapGridPoint point)
            {
                host.RecordStoryRegionPosition(currentGrid, point);
                currentGrid = point;
                if (host.avatar != null) host.avatar.transform.position = GridToWorld(point);
                if (host.localSave != null)
                {
                    host.localSave.gridX = point.X;
                    host.localSave.gridY = point.Y;
                }
            }

            public Vector3 GridToWorld(MapGridPoint point) => host.mapGridProjection.GridToWorld(point.X, point.Y, -.1f);
        }
    }
}
