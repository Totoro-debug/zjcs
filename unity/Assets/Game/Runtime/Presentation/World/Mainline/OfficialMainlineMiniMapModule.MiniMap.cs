using System;
using System.Globalization;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.World;
using Zjcs.Official.World.Map13MiniMap;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class OfficialMainlineMiniMapModule
        {
            private GameObject nativeMiniMap;
            private TMP_Text miniMapRegionInfo, miniMapRegionProgress;
            public OfficialMap11UiData miniMapUiData;
            public GameObject nativeMiniMapCharacter, fullMiniMapPanel;
            private Camera fullMiniMapCamera;
            private MiniMapCameraController fullMiniMapController;

            // MiniMapMaskedUILoader.OnEnableAndInited / MiniMapMaskedUI.Start.
            private void InitializeNativeMiniMap()
            {
                miniMapUiData = host.NativeUi.Data;
                OfficialMap11UiComponent loader = miniMapUiData.components.Single(value =>
                    value.panel == "WorldCanvas" && value.type == "MiniMapMaskedUILoader");
                Transform slot = host.hud.ui.Find("WorldCanvas", loader.fields.mContextSlot)?.transform;
                GameObject prefab = Resources.Load<GameObject>(host.NativeUiResource("MiniMapMaskedUI"));
                if (slot == null || prefab == null) throw new InvalidDataException("Official minimap loader binding is missing.");
                nativeMiniMap = Instantiate(prefab, slot, false);
                nativeMiniMap.name = "MiniMapMaskedUI";
                Transform Find(string path) => nativeMiniMap.transform.Find(path.Substring("/MiniMapMaskedUI/".Length));
                // The offline configuration owns one local channel per map, so
                // the original channel selector stays hidden at the same
                // <=1 threshold used by PublicMapBranchLineBtn.IsShowBtn.
                var branch = miniMapUiData.components.Single(value => value.panel == "MiniMapMaskedUI"
                    && value.type == "PublicMapBranchLineBtn").fields;
                Find(branch.mContent).gameObject.SetActive(host.MapProfile.LocalChannelCount > 1);
                OfficialMap11UiComponentFields fields = miniMapUiData.components.Single(value =>
                    value.panel == "MiniMapMaskedUI" && value.type == "MiniMapMaskedUI").fields;
                minimapImage = Find(fields.mRawImage).GetComponent<RawImage>();
                minimapImage.texture = minimapTexture;
                minimapImage.raycastTarget = true;
                Find(fields.MiniMapBtn).GetComponent<Button>().onClick.AddListener(ToggleExpandedMinimap);
                fields = miniMapUiData.components.Single(value => value.panel == "MiniMapMaskedUI" && value.type == "AreaInfoUI").fields;
                miniMapRegionInfo = Find(fields.MyRegionInfoText).GetComponent<TMP_Text>();
                miniMapRegionProgress = Find(fields.MyRegionProgress).GetComponent<TMP_Text>();
                minimapCamera.orthographicSize = miniMapUiData.minimapSettings.MiniMapUICameraOrthographicSize;
                nativeMiniMapCharacter = Instantiate(Resources.Load<GameObject>(host.NativeUiResource("MinimapCharacter")), minimapCamera.transform.parent, false);
                SetLayerRecursively(nativeMiniMapCharacter, 30);
            }

            // MiniMapCharacterManager.SetPosition / AreaInfoUI.UpdateContent.
            private void RefreshNativeMiniMap()
            {
                if (nativeMiniMap == null || host.avatar == null || minimapCamera == null || miniMapWorldData == null) return;
                Vector3 position = host.avatar.transform.position;
                minimapCamera.transform.position = new Vector3(position.x, position.y, -50);
                nativeMiniMapCharacter.transform.position = new Vector3(position.x, position.y, 0);
                var grid = host.navigation.currentGrid;
                if (grid.X < 0 || grid.Y < 0) return;
                int region = miniMapWorldData.GridToRegion(host.mapClassId,
                    new Zjcs.Official.World.NativeTerrain.Common.Pos2d(grid.X, grid.Y));
                if (region < 0) return;
                string Text(string key) => miniMapUiData.texts.Single(value => value.key == key).value;
                string infoFormat = miniMapUiData.panels.Single(value => value.key == "MiniMapMaskedUI").nodes
                    .Single(value => value.path.EndsWith("/Info/RegionInfo", StringComparison.Ordinal)).text_value;
                miniMapRegionInfo.text = string.Format(CultureInfo.CurrentCulture, infoFormat, Text("region_" + host.mapClassId + "_" + region),
                    string.Format(CultureInfo.CurrentCulture, Text("map_pos_info"), grid.X, grid.Y));
                string progressFormat = miniMapUiData.panels.Single(value => value.key == "MiniMapMaskedUI").nodes
                    .Single(value => value.path.EndsWith("/AreaPrecentText", StringComparison.Ordinal)).text_value;
                int percent = host.regions.regionPointLimits.TryGetValue(region, out int maximum) && maximum > 0
                    && host.regions.regionPoints.TryGetValue(region, out int points) ? points * 100 / maximum : 0;
                miniMapRegionProgress.text = string.Format(CultureInfo.CurrentCulture, progressFormat, percent);
            }

            private void ToggleNativeFullMiniMap()
            {
                if (fullMiniMapPanel != null) { CloseNativeFullMiniMap(); return; }
                if (host.hud.ui.NativeWindows != null)
                {
                    host.hud.ui.NativeWindows.OpenPrefab("MiniMapFullScreenPanel", InitializeNativeFullMiniMap,
                        _ => host.hud.ui.RefreshNativeWorldHudVisibility());
                    return;
                }
                InitializeNativeFullMiniMap(Instantiate(Resources.Load<GameObject>(host.NativeUiResource("MiniMapFullScreenPanel")),
                    host.hud.ui.OverlayRoot, false));
                fullMiniMapPanel.SetActive(true);
                host.hud.ui.SetPanelActive("WorldCanvas", false);
            }

            private void InitializeNativeFullMiniMap(GameObject window)
            {
                fullMiniMapPanel = window;
                fullMiniMapPanel.SetActive(false);
                Transform Find(string path) => path == "/MiniMapFullScreenPanel" ? fullMiniMapPanel.transform
                    : fullMiniMapPanel.transform.Find(path.Substring("/MiniMapFullScreenPanel/".Length));
                var fields = miniMapUiData.components.Single(value => value.panel == "MiniMapFullScreenPanel"
                    && value.type == "MiniMapFullScreenPanel").fields;
                var title = miniMapUiData.components.Single(value => value.panel == "MiniMapFullScreenPanel" && value.type == "PanelTitle").fields;
                Find(title.TitleTxt).GetComponent<TMP_Text>().text = miniMapUiData.texts.Single(value => value.key == "Mainland_" + host.mapClassId).value;
                var controller = miniMapUiData.components.Single(value => value.panel == "MiniMapFullScreenPanel"
                    && value.type == "MiniMapCameraController").fields;
                var cameraSettings = miniMapUiData.components.Single(value => value.panel == "MiniMapFullScreenPanel" && value.type == "Camera").fields;
                fullMiniMapCamera = Find(controller.mMiniMapCamera).gameObject.AddComponent<Camera>();
                fullMiniMapCamera.orthographic = true;
                fullMiniMapCamera.nearClipPlane = cameraSettings.nearClip;
                fullMiniMapCamera.farClipPlane = cameraSettings.farClip;
                fullMiniMapCamera.backgroundColor = cameraSettings.backgroundColor;
                fullMiniMapCamera.clearFlags = (CameraClearFlags)cameraSettings.clearFlags;
                fullMiniMapCamera.depth = host.worldCamera.depth + 1;
                fullMiniMapCamera.cullingMask = 1 << 30;
                fullMiniMapCamera.aspect = (float)Screen.width / Screen.height;
                // The original camera clips -5..5 around the minimap geometry plane.
                fullMiniMapCamera.transform.position = new Vector3(host.avatar.transform.position.x, host.avatar.transform.position.y, 0);
                var input = miniMapUiData.components.Single(value => value.panel == "MiniMapFullScreenPanel" && value.type == "UITouchInput").fields;
                var touchInput = Find(controller.myInput).gameObject.AddComponent<UITouchInput>();
                touchInput.Data = input.dragSettings;
                touchInput.Data.Target = fullMiniMapCamera.transform;
                fullMiniMapController = fullMiniMapCamera.gameObject.AddComponent<MiniMapCameraController>();
                fullMiniMapController.BindDirectCamera(fullMiniMapCamera, touchInput, controller.ScaleFactor);
                Slider slider = Find(fields.Slider).GetComponent<Slider>();
                slider.interactable = true;
                fullMiniMapController.OnCameraOrthographicSizeUpdate += camera =>
                {
                    slider.SetValueWithoutNotify(camera.GetZoomRate());
                    float height = camera.MiniMapCamera.orthographicSize * 2f;
                    camera.myInput.Data.SetTargetBounds(new Bounds(camera.MiniMapCamera.transform.position,
                        new Vector3(height * camera.MiniMapCamera.aspect, height, 0)));
                    RefreshNativeMiniMapMarkScale();
                };
                slider.onValueChanged.AddListener(fullMiniMapController.SetZoomRate);
                InitializeNativeMiniMapTabs();
                SwitchNativeFullMiniMap(host.mapClassId);
                OfficialMainlineUiCatalog.BindObjectStates(fullMiniMapPanel, fields, Find)
                    .SetState(miniMapUiData.minimapSettings.ShowMapSwitch);
                InitializeMiniMapFilter();
                Find("/MiniMapFullScreenPanel/Content/CloseBtn_dark").GetComponent<Button>().onClick.AddListener(CloseNativeFullMiniMap);
            }

            public void CloseNativeFullMiniMap()
            {
                if (fullMiniMapPanel && host.hud.ui.NativeWindows != null)
                {
                    host.hud.ui.NativeWindows.Close("MiniMapFullScreenPanel");
                    return;
                }
                ReleaseNativeFullMiniMap();
            }

            public void OnNativeMiniMapWindowClosed(GameObject window)
            {
                if (ReferenceEquals(fullMiniMapPanel, window)) ReleaseNativeFullMiniMap();
            }

            private void ReleaseNativeFullMiniMap()
            {
                bool wasOpen = fullMiniMapPanel != null;
                bool native = host.hud?.ui?.NativeWindows != null;
                if (wasOpen && !native)
                {
                    fullMiniMapPanel.SetActive(false);
                    Destroy(fullMiniMapPanel);
                }
                fullMiniMapPanel = null;
                fullMiniMapCamera = null;
                fullMiniMapController = null;
                RestoreCurrentNativeMiniMap();
                RefreshNativeMiniMapMarkScale();
                if (wasOpen && !native) host.hud?.ui?.SetPanelActive("WorldCanvas", true);
            }
        }
    }
}
