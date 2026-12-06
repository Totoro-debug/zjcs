using System;
using TMPro;
using UnityEngine;
using Zjcs.Offline.World;
using Zjcs.Offline.World.MainlineMiniMap;
using Zjcs.Offline.World.NativeLabelResources;
using Zjcs.Offline.World.NativeMap13;
using Zjcs.Offline.World.NativeMap13MiniMapResources;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeMap13Labels;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class OfficialMainlineMiniMapModule
        {
            public MainlineMiniMapWorldData miniMapWorldData;
            public MainlineMiniMapMarkerCatalog resourceMarkerCatalog;
            private MainlineMapLabelContext resourcePointLabels;
            private LocalMiniMapResourcePointContext resourcePointContext;
            public MiniMapResourcePointManager nativeResourcePoints;

            private void InitializeNativeResourcePoints(Transform parent)
            {
                EnsureTrackingWorldData();
                EnsureMiniMapFilterState();
                var definition = host.session.Definition;
                var data = miniMapWorldData.CreateLabelData(host.mapClassId, (SubRank)miniMapUiData.suppressUnlockRank);
                var font = Resources.Load<NativeMap13AssetCatalog>("Map13/Native/native-text-catalog")
                    .Load<TMP_FontAsset>("Assets/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset");
                resourcePointLabels = new MainlineMapLabelContext(data, new MainlineNativeGroundState(host), host,
                    Resources.Load<CombatRatingConfig>("Map13/Native/combat-rating-config"), font,
                    new LocalLanguageFiles(Application.streamingAssetsPath),
                    new OfflineCharacterRankRegionTime(definition, () => host.progressionSave.Save.Player, () => DateTime.Now));
                var assets = Resources.Load<MiniMapResourcePointAssets>(host.MapProfile.Resource("Native/current-resource-point-assets"));
                resourcePointContext = new LocalMiniMapResourcePointContext(assets, resourcePointLabels,
                    path => host.tracking?.ResourcePointSprite(path));
                GameObject instance = Instantiate(assets.ManagerPrefab, parent, false);
                nativeResourcePoints = instance.GetComponent<MiniMapResourcePointManager>();
                nativeResourcePoints.Init(resourcePointContext);
                SetLayerRecursively(instance, 30);
            }

            public void EnsureTrackingResources()
            {
                EnsureTrackingWorldData();
                if (!nativeResourcePoints && Resources.Load<MiniMapResourcePointAssets>(host.MapProfile.Resource("Native/current-resource-point-assets")))
                    InitializeNativeResourcePoints(minimapCamera ? minimapCamera.transform.parent : host.mapRoot);
            }

            private void EnsureTrackingWorldData()
            {
                if (resourceMarkerCatalog != null && miniMapWorldData != null) return;
                // The original UI data carries the common suppression rank. A map
                // without the formal HUD uses the same already migrated settings.
                if (miniMapUiData == null)
                    miniMapUiData = JsonUtility.FromJson<OfficialMap11UiData>(Resources.Load<TextAsset>("Map11/UI/catalog").text);
                resourceMarkerCatalog = new MainlineMiniMapMarkerCatalog(
                    Resources.Load<TextAsset>("MainlineMiniMap/current-marker-data"),
                    Resources.Load<NativeMap13AssetCatalog>("MainlineMiniMap/current-marker-assets"));
                miniMapWorldData = new MainlineMiniMapWorldData(new[] { host.session.Definition },
                    Resources.Load<TextAsset>("MainlineMiniMap/current-region-displays"),
                    Resources.Load<TextAsset>("MainlineMiniMap/current-entity-data"));
            }

            private void RefreshNativeResourcePoints()
            {
                if (nativeResourcePoints == null) return;
                resourcePointLabels.Refresh();
                bool current = fullMiniMapPanel == null || fullMiniMapClassId == host.mapClassId;
                nativeResourcePoints.gameObject.SetActive(current);
                if (!current) return;
                int boardCount = nativeResourcePoints.transform.childCount;
                foreach (var layer in nativeResourcePoints.ForeachLayer())
                {
                    bool selected = miniMapFilters.TryGetValue(layer.Key.ToString(), out bool value) && value;
                    if (selected) nativeResourcePoints.Select(layer.Key);
                    else nativeResourcePoints.CancelSelect(layer.Key);
                }
                // Original payloads use MiniMap layer 20. The existing host owns
                // a separate camera on layer 30; include lazily created boards.
                if (nativeResourcePoints.transform.childCount != boardCount)
                    SetLayerRecursively(nativeResourcePoints.gameObject, 30);
            }

            private void DisposeNativeResourcePoints()
            {
                if (nativeResourcePoints != null)
                {
                    nativeResourcePoints.gameObject.SetActive(false);
                    Destroy(nativeResourcePoints.gameObject);
                    nativeResourcePoints = null;
                }
                resourcePointContext?.Dispose();
                resourcePointContext = null;
                resourcePointLabels?.Dispose();
                resourcePointLabels = null;
                resourceMarkerCatalog = null;
                miniMapWorldData = null;
            }
        }
    }
}
