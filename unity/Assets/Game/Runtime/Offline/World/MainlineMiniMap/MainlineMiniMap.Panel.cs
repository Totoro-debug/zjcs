using System;
using System.Collections.Generic;
using System.IO;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TeamUI;
using Zjcs.Offline.World.NativeMap13MiniMapResources;
using Object = UnityEngine.Object;
using LabelUIBase = Zjcs.Official.World.NativeMap13Labels.UIBase;

namespace Zjcs.Offline.World.MainlineMiniMap
{
    public sealed class MainlineMiniMapPanelBindings
    {
        public MiniMapFullScreenContext State;
        public MiniMapDirectionContext Direction;
        public MainlineMiniMapHudBindings UI;
        public IMiniMapMarkFilterServices Filters;
        public IMiniMapFilterPersistentState FilterState;
        public IProfessionPlayerInfoBindings Player;
        public ICharacterPortraitManager Portraits;
        public IMap13PopupWindowHost Windows;
        public Func<int, MiniMapManagedContext> GetVisitedMapState;
        public Func<int, IMapRegionTime> GetVisitedMapRegionTime;
        public IMiniMapOfflineDataSource VisitedMapData;
    }

    public sealed partial class MainlineMiniMap
    {
        private GameObject panelObject;
        private MiniMapFullScreenContext panelState;
        private readonly Dictionary<MainlineMiniMapRoot, MainlineMiniMap> visitedMaps = new();

        public void OpenFullScreen(GameObject prefab, Transform parent, MainlineMiniMapPanelBindings bindings)
        {
            if (disposed) throw new ObjectDisposedException(nameof(MainlineMiniMap));
            if (panelObject != null) throw new InvalidOperationException("This minimap already owns a fullscreen window.");
            var ui = bindings?.UI;
            if (prefab == null || parent == null || bindings?.State == null || bindings.Direction == null
                || bindings.Filters == null || bindings.FilterState == null || bindings.Player == null
                || bindings.Portraits == null || bindings.Windows == null || ui?.LanguageUI == null
                || ui.Language == null || ui.Text == null || ui.Fonts == null || ui.LanguageGroups == null
                || ui.PlaySound == null || bindings.State.CurrentMiniMap != null
                || bindings.GetVisitedMapState == null
                || bindings.State.CurrentMapClassId != root.MapClassId
                || root.NonMaskableManager == null
                || bindings.Direction.FullScreen != bindings.State
                || bindings.Direction.Characters != root.Bindings.Characters)
                throw new ArgumentException("Complete original fullscreen bindings for this minimap are required.");
            var inactive = new GameObject("MiniMapPanelBinding");
            inactive.SetActive(false);
            try
            {
                panelObject = Object.Instantiate(prefab, inactive.transform, false);
                panelObject.SetActive(false);
                var panel = panelObject.GetComponent<MiniMapFullScreenPanel>();
                if (panel == null || panel.CameraController == null || panel.ScrollRect == null
                    || panelObject.GetComponent<PopupWindow>() == null
                    || panelObject.GetComponentInChildren<MiniMapMarkUIFilter>(true) == null)
                    throw new ArgumentException("The complete original fullscreen minimap prefab is required.");
                panelState = bindings.State;
                panelState.CurrentMiniMap = root;
                panel.Context = panelState;
                panel.MountVisitedMap = (mapId, slot) => MountVisitedMap(mapId, slot, bindings);
                panel.ReleaseVisitedMap = map =>
                {
                    if (visitedMaps.Remove(map, out var preview))
                        preview.Dispose();
                };
                panel.ScrollRect.DefaultPrefabSource.InstantiatePrefab = (template, slot, worldPositionStays) =>
                {
                    var tab = Object.Instantiate(template, slot, worldPositionStays);
                    BindLanguageAndSound(tab, ui);
                    return tab;
                };
                // Original WindowManager initializes the window before Awake.
                panel.Init(root.MapClassId);
                foreach (var label in panelObject.GetComponentsInChildren<LabelUIBase>(true))
                    label.Services = root.Bindings.State.LabelServices;
                foreach (var camera in panelObject.GetComponentsInChildren<MiniMapCameraController>(true))
                    camera.Settings = root.Bindings.Settings;
                foreach (var direction in panelObject.GetComponentsInChildren<MiniDirectionGuiderBase>(true))
                    direction.Context = bindings.Direction;
                foreach (var filter in panelObject.GetComponentsInChildren<MiniMapMarkUIFilter>(true))
                { filter.Services = bindings.Filters; filter.PersistentState = bindings.FilterState; }
                BindLanguageAndSound(panelObject, ui);
                foreach (var close in panelObject.GetComponentsInChildren<MiniMapPanelCloseWindowBtn>(true)) close.Context = panelState;
                foreach (var player in panelObject.GetComponentsInChildren<PlayerInfoUI>(true)) player.ConfigureInfo(bindings.Player);
                foreach (var player in panelObject.GetComponentsInChildren<PlayerIconMe>(true)) player.ConfigureInfo(bindings.Player);
                foreach (var portrait in panelObject.GetComponentsInChildren<TeamHeadCharacterPortrait>(true)) portrait.Bind(bindings.Portraits);
                foreach (var window in panelObject.GetComponentsInChildren<PopupWindow>(true)) window.WindowManager = bindings.Windows;
                panelObject.transform.SetParent(parent, false);
                panelObject.GetComponent<PopupWindow>().Show().Forget();
            }
            catch { CloseFullScreen(); throw; }
            finally { Object.Destroy(inactive); }
        }

        private MainlineMiniMapRoot MountVisitedMap(int mapId, Transform slot, MainlineMiniMapPanelBindings panelBindings)
        {
            var state = panelBindings.GetVisitedMapState(mapId);
            if (state == null)
                return null;
            if (state.MapClassId != mapId || state.CurrentMapClassId != root.MapClassId)
                throw new InvalidDataException("Visited minimap identity differs from the requested map.");

            var path = $"Map{mapId}/Native";
            var prefab = Resources.Load<GameObject>(path + "/mini-map-root");
            var resources = Resources.Load<MiniMapResourcePointAssets>(path + "/current-resource-point-assets");
            if (prefab == null || resources == null)
                throw new InvalidDataException($"Original minimap assets are unavailable for map {mapId}.");

            var current = root.Bindings;
            var bindings = new MainlineMiniMapBindings
            {
                State = state,
                WorldData = current.WorldData,
                Entities = new MainlineMiniMapEntityIndex(current.WorldData, mapId),
                Settings = current.Settings,
                MinimapConfigId = current.WorldData.GetMinimapConfigId(mapId),
                MapViewRangeExtraSize = current.MapViewRangeExtraSize,
                Characters = current.Characters,
                NonMaskableManager = root.NonMaskableManager,
                RegionTime = panelBindings.GetVisitedMapRegionTime?.Invoke(mapId),
                OfflineData = panelBindings.VisitedMapData ?? current.OfflineData,
                MarkerServices = current.MarkerServices,
                MarkerPerformance = current.MarkerPerformance,
                ClickInput = current.ClickInput,
                CameraControl = current.CameraControl,
                ClickPublisher = current.ClickPublisher
            };
            var preview = Create(prefab, slot, bindings, resources);
            visitedMaps.Add(preview.root, preview);
            return preview.root;
        }

        public void CloseFullScreen()
        {
            if (panelObject != null)
            {
                if (panelObject.activeSelf) panelObject.GetComponent<PopupWindow>()?.Hide(instant: true).Forget();
                panelObject.SetActive(false);
                Object.Destroy(panelObject);
                panelObject = null;
            }
            foreach (var preview in visitedMaps.Values)
                preview.Dispose();
            visitedMaps.Clear();
            if (panelState != null) panelState.CurrentMiniMap = null;
            panelState = null;
        }
    }
}
