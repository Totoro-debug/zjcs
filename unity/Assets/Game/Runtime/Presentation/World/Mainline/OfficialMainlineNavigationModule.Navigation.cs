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
                if (storyMovementLocked) return;
                if (host.entityView == null || !host.entityView.TrySelectScreenPosition(press.Value))
                    TryMoveToPointer(press.Value);
            }

            public void LockPlayerMovementForStory() => storyMovementLocked = true;

            public void UnlockPlayerMovementForStory() => storyMovementLocked = false;

            private void TryMoveToPointer(Vector2 pointer)
            {
                if (movementPath != null || host.battleController != null) return;
                if (!host.mapGridProjection.TryScreenToWorld(host.worldCamera, pointer, out Vector3 world)) return;
                Vector2Int cell = host.mapGridProjection.WorldToGrid(world);
                if (TryStartMovement(new MapGridPoint(cell.x, cell.y), null)) MoveClickSucceeded?.Invoke();
            }

            public void OnEntitySelected(OfficialMap10EntityInfo entity)
            {
                if (entity == null || entity.Grid == null || entity.Grid.Length != 2 || host.battleController != null)
                    return;
                if (!host.mapEntities.TryGetValue(entity.PlacementId, out Map10RuntimeEntity record)) return;
                if (host.puzzleModule.HasOverlapDetector(record.PlacementId))
                {
                    StartMovement(record.Grid, null);
                    return;
                }
                if (host.MapProfile.HasNativeUi && record.TypeId == 202 && host.statues.IsGoddessActivated(record))
                {
                    host.statues.ShowGoddessDialog(record);
                    EntityClickSucceeded?.Invoke();
                    return;
                }
                if (TryStartMovement(record.Grid, record)) EntityClickSucceeded?.Invoke();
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

            public void StartMovement(MapGridPoint target, Map10RuntimeEntity interact)
                => TryStartMovement(target, interact);

            private bool TryStartMovement(MapGridPoint target, Map10RuntimeEntity interact)
            {
                if (movementPath != null || host.battleController != null) return false;
                bool originalRange = host.puzzleModule.UsesConfiguredInteractionRange && interact != null;
                Func<MapGridPoint, bool> canInteract = interact == null ? null
                    : originalRange ? point => InOriginalInteractionRange(interact, point)
                    : point => Manhattan(point, target) <= 1;
                if (originalRange && canInteract(currentGrid))
                {
                    host.Interact(interact);
                    return true;
                }
                bool preciseTarget = interact == null || originalRange;
                List<MapGridPoint> path = FindPath(currentGrid, target, preciseTarget,
                    preciseTarget ? 0 : 1, canInteract);
                if (path == null)
                {
                    movementCompletion = null;
                    return false;
                }
                if (path.Count == 0)
                {
                    if (canInteract != null && canInteract(currentGrid)) host.Interact(interact);
                    if (currentGrid.Equals(target))
                    {
                        Action complete = movementCompletion;
                        movementCompletion = null;
                        complete?.Invoke();
                    }
                    return true;
                }
                pendingInteraction = interact;
                movementPath = path;
                movementIndex = path[0].Equals(currentGrid) ? 1 : 0;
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
            }

            private static readonly IReadOnlyList<MapGridPoint> SingleCellBody =
                Array.AsReadOnly(new[] { new MapGridPoint(0, 0) });

            public List<MapGridPoint> FindPath(MapGridPoint start, MapGridPoint target,
                bool preciseTarget = true, int preferDistance = 0, Func<MapGridPoint, bool> canEnd = null)
                => FindGridPath(host.puzzleModule.FindPath, start, target, preciseTarget, preferDistance, canEnd);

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
                storyTransferActive = true;
                if (movementIndex >= movementPath.Count) FinishMovement();
            }

            public void AdvanceMovement(float deltaTime)
            {
                if (movementPath == null || movementIndex >= movementPath.Count)
                {
                    FinishMovement();
                    return;
                }
                MapGridPoint point = movementPath[movementIndex];
                Vector3 target = GridToWorld(point);
                host.avatar.transform.position = Vector3.MoveTowards(host.avatar.transform.position, target,
                    MovementSpeed * deltaTime);
                if (Vector2.Distance(host.avatar.transform.position, target) < 0.025f)
                {
                    if (!host.puzzleModule.MovePlayer(point))
                    {
                        movementPath = null;
                        movementIndex = 0;
                        pendingInteraction = null;
                        movementCompletion = null;
                        return;
                    }
                    movementIndex++;
                    if (movementIndex >= movementPath.Count) FinishMovement();
                }
            }

            private void FinishMovement()
            {
                if (movementPath != null && movementPath.Count > 0)
                    currentGrid = movementPath[movementPath.Count - 1];
                movementPath = null;
                movementIndex = 0;
                if (!host.puzzleModule.UsesConfiguredInteractionRange) host.SaveLocalProgress();
                Map10RuntimeEntity selected = pendingInteraction;
                pendingInteraction = null;
                if (selected != null && (!host.puzzleModule.UsesConfiguredInteractionRange || InOriginalInteractionRange(selected, currentGrid)))
                    host.Interact(selected);
                Action complete = movementCompletion;
                movementCompletion = null;
                storyTransferActive = false;
                complete?.Invoke();
            }

            private bool InOriginalInteractionRange(Map10RuntimeEntity entity, MapGridPoint point)
            {
                if (host.puzzleModule.HasInteractionRangeOverride(entity, point)) return true;
                // WorldStageComponent.InInteractiveRange uses the configured offsets from GridTransform.Pos.
                var range = host.puzzleModule.InteractionRange(entity.PlacementId);
                return range != null && range.Any(offset =>
                    point.X == entity.Grid.X + offset.X && point.Y == entity.Grid.Y + offset.Y);
            }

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
                SetAvatarPosition(target);
                host.SaveLocalProgress();
            }

            public void SetAvatarPosition(MapGridPoint point)
            {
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
