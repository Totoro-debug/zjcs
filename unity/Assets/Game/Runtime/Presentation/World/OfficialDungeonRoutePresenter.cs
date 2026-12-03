using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.World;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.World
{
    // Shared DailyDungeonBigMapDialog rendering; callers retain room/exit decisions.
    public sealed class OfficialDungeonRoutePresenter : MonoBehaviour, LoopScrollDataSource
    {
        private DailyDungeonModule module;
        private Action<int> selectRoom;
        private UnityEngine.Events.UnityAction closeHandler;
        private WorldDailyDungeonRoute route;
        private int mapGroupId;
        private bool initialized, choosing;
        private OfficialDungeonUiBindingRuntime.RouteWindowView window;
        private DailyDungeonRoomSelectionState selection;
        private int displayedSeconds = -1;
        private Action closeRequested;
        private RouteWindowService windows;

        private sealed class RouteWindowService : IProfessionWindowService, IDisposable
        {
            private readonly Action close;
            private readonly Dictionary<Action, IDisposable> observers = new Dictionary<Action, IDisposable>();
            public RouteWindowService(Action value) => close = value;
            public void CloseLast() => close();
            public void Close(GameObject window) => close();
            public void ObserveDestroyed(WorldPopupWindow window, Action callback)
            {
                StopObservingDestroyed(window, callback);
                observers.Add(callback, window.OnWindowDestory.Subscribe(callback));
            }
            public void StopObservingDestroyed(WorldPopupWindow window, Action callback)
            {
                if (observers.TryGetValue(callback, out var subscription))
                { subscription.Dispose(); observers.Remove(callback); }
            }
            public void Dispose()
            {
                foreach (var subscription in observers.Values) subscription.Dispose();
                observers.Clear();
            }
        }

        private void OnDestroy() => windows?.Dispose();

        private void RefreshAfterOpening(WorldPopupWindow popup)
        {
            popup.OnShow -= RefreshAfterOpening;
            // The opening clip can give the route viewport its first usable size.
            if (module?.ActiveRun != null && window.Scroll.content.childCount == 0)
                Render();
        }

        public static void Refresh(GameObject root, DailyDungeonModule module,
            Action<int> selectRoom, Action close)
        {
            if (root == null) throw new ArgumentNullException(nameof(root));
            if (module == null) throw new ArgumentNullException(nameof(module));
            if (selectRoom == null) throw new ArgumentNullException(nameof(selectRoom));
            if (close == null) throw new ArgumentNullException(nameof(close));
            var presenter = root.GetComponent<OfficialDungeonRoutePresenter>()
                ?? root.AddComponent<OfficialDungeonRoutePresenter>();
            if (!presenter.initialized)
            {
                OfficialDungeonUiBindingRuntime.Apply(root, "DailyDungeonBigMapDialog");
                presenter.initialized = true;
            }
            Button closeButton = root.GetComponentsInChildren<Button>(true).Single(value => value.name == "CloseBtn");
            if (presenter.closeHandler != null) closeButton.onClick.RemoveListener(presenter.closeHandler);
            presenter.closeRequested = close;
            var nativeClose = closeButton.GetComponent<CloseWindowBtn>();
            if (nativeClose != null)
            {
                if (presenter.windows == null)
                {
                    presenter.windows = new RouteWindowService(() => presenter.closeRequested());
                    nativeClose.Init(presenter.windows);
                }
            }
            else
            {
                presenter.closeHandler = () => presenter.closeRequested();
                closeButton.onClick.AddListener(presenter.closeHandler);
            }
            presenter.module = module;
            presenter.selectRoom = selectRoom;
            presenter.Render();
            if (root.TryGetComponent(out WorldPopupWindow popup)
                && (popup.State == WorldPopupWindow.EState.None || popup.State == WorldPopupWindow.EState.Showing))
            {
                popup.OnShow -= presenter.RefreshAfterOpening;
                popup.OnShow += presenter.RefreshAfterOpening;
            }
        }

        private void Render()
        {
            DailyDungeonRouteHudModel hud = module.BuildRouteHudModel();
            if (hud == null) return;
            DailyDungeonRunSave run = hud.Run;
            DailyDungeonRuntimeMap map = hud.Map;
            if (map == null) throw new InvalidDataException("Original dungeon route map is missing.");
            choosing = hud.IsSelectingNextRoom;
            module.BeginRoomSelection(DateTime.UtcNow.Ticks);
            window = OfficialDungeonUiBindingRuntime.ConfigureRouteWindow(gameObject, choosing);
            displayedSeconds = -1;
            RefreshCountdown();
            if (window.Grid == null || window.Scroll == null)
                throw new InvalidDataException("Original dungeon route grid/scroll bindings are incomplete.");
            if (route == null || mapGroupId != run.mapGroupId)
            {
                route = new WorldDailyDungeonRoute {
                    ColumnCount = map.columnCount, RowCount = map.rowCount, RoomArray = map.roomArray };
                foreach (int roomId in map.roomArray.Where(value => value > 0).Distinct())
                {
                    DailyDungeonRuntimeRoom room = module.FindRoom(roomId);
                    if (room == null) throw new InvalidDataException("Original route room is missing: " + roomId);
                    route.Rooms.Add(roomId, new WorldDailyDungeonRoute.Room {
                        Id = roomId, Type = room.type, NextRoomIds = room.nextRoomIds ?? Array.Empty<int>() });
                }
                OfficialDungeonUiBindingRuntime.BindRouteStyles(route);
                mapGroupId = run.mapGroupId;
            }
            route.CurrentRoomId = run.currentRoomId;
            route.FinishedRoomIdList = new HashSet<int>(run.clearedRoomIds);
            window.Grid.constraintCount = map.columnCount;
            window.Scroll.dataSource = this;
            window.Scroll.totalCount = map.rowCount * map.columnCount;
            var coordinates = route.GetCoordinatesByRoomId(run.currentRoomId);
            int index = route.GetIndexByCoordinates(coordinates.x + (choosing ? -1 : -2), coordinates.y);
            window.Scroll.RefillCells(Mathf.Clamp(index, 0, window.Scroll.totalCount));
            OfficialDungeonUiBindingRuntime.RefreshRouteGrades(gameObject, window,
                hud.GradeRows, map.rowCount);
        }

        private void RefreshCountdown()
        {
            selection = module.BuildRoomSelectionState(DateTime.UtcNow.Ticks);
            window.Countdown.gameObject.SetActive(choosing && selection != null);
            if (selection != null && displayedSeconds != selection.RemainingSeconds)
            {
                displayedSeconds = selection.RemainingSeconds;
                window.Countdown.Format(displayedSeconds);
            }
        }

        private void Update()
        {
            if (!initialized || !choosing || module == null || window == null) return;
            RefreshCountdown();
            if (module.TrySelectTimedOutRoom(DateTime.UtcNow.Ticks, out int roomId))
                Advance(roomId);
        }

        private void Advance(int roomId)
        {
            choosing = false;
            selectRoom(roomId);
            if (this && module.ActiveRun != null) Render();
        }

        public void ProvideData(Transform cell, int index)
        {
            int roomId = route.GetRoomIdByIndex(index);
            WorldDailyDungeonRoomItem view = OfficialDungeonUiBindingRuntime.BindRouteRoom(cell.gameObject);
            view.RefreshView(roomId, route, choosing);
            if (choosing && selection != null) view.ShowSelectedRoom(selection.NextRoomId, route);
            cell.name = "Room_" + roomId;
            DailyDungeonRunSave run = module.ActiveRun;
            view.ClickBtn.interactable = run != null && roomId > 0 && !run.privateRouteComplete
                && !run.clearedRoomIds.Contains(roomId) && (roomId == run.currentRoomId
                    || run.clearedRoomIds.Contains(run.currentRoomId)
                    && route.Rooms[run.currentRoomId].NextRoomIds.Contains(roomId));
            view.ClickBtn.onClick.RemoveAllListeners();
            view.ClickBtn.onClick.AddListener(() => {
                if (roomId != route.CurrentRoomId) view.ShowSelectedRoom(roomId, route);
                Advance(roomId);
            });
        }
    }
}
