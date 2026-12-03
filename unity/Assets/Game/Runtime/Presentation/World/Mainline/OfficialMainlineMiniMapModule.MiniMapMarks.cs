using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class OfficialMainlineMiniMapModule
        {
            private sealed class NativeMiniMapMark
            {
                public GameObject Root;
                public (string Type, StateSwitcher<int> Switcher)[] StateSupports;
                public (Transform Content, Vector3 OriginalScale, float DefaultThreshold)[] SizeSupports;
            }
            private readonly Dictionary<int, NativeMiniMapMark> nativeMiniMapMarks = new Dictionary<int, NativeMiniMapMark>();

            // MiniMapMarkManager.CreateMark / MiniMapEntityMark.GetEntityMarkPos.
            public void RefreshNativeMiniMapMarks()
            {
                if (miniMapUiData?.minimapMarkBindings == null || minimapCamera == null) return;
                foreach (var binding in miniMapUiData.minimapMarkBindings)
                {
                    var entity = host.mapEntities[binding.placementId];
                    // Consume the same latest state as the world. Removal animations
                    // may keep a world object alive after its logical entity ended.
                    if (!entityPresentations.TryGetValue(entity.PlacementId, out var presentation)) continue;
                    int state = presentation.State;
                    bool completed = state == binding.completeState;
                    bool active = presentation.Active && !(binding.hideInEnd && completed)
                        && (!host.regions.IsPublicRegion(entity.Region)
                            || resourceMarkerCatalog.GetExtend(entity.EntityClassId)?.MiniMapMarkShowInPublic == true);
                    if (!nativeMiniMapMarks.TryGetValue(entity.PlacementId, out var mark))
                    {
                        if (!active) continue;
                        var root = Instantiate(Resources.Load<GameObject>(host.NativeUiResource("") + binding.key), minimapCamera.transform.parent, false);
                        root.name = binding.key + "_" + binding.placementId;
                        SetLayerRecursively(root, 30);
                        mark = BindNativeMiniMapMark(root, binding.key);
                        nativeMiniMapMarks.Add(entity.PlacementId, mark);
                    }
                    Vector3 position = host.navigation.GridToWorld(entity.Grid);
                    mark.Root.transform.localPosition = new Vector3(position.x + binding.offset.x, position.y + binding.offset.y, 0);
                    bool selected = !miniMapFilters.TryGetValue(binding.key, out bool filter) || filter;
                    mark.Root.SetActive(active && selected && (fullMiniMapPanel == null || fullMiniMapClassId == host.mapClassId));
                    foreach (var support in mark.StateSupports)
                    {
                        support.Switcher.SetState(support.Type switch
                        {
                            "MiniMapActiveSwitcherSupport" => completed ? 1 : 0,
                            "MiniMapWorldStageSwitcherSupport" => state,
                            "MiniMapActiveByNPCVisibleSupporter" => active ? 1 : 0,
                            _ => 0
                        });
                    }
                }
                RefreshNativeMiniMapMarkScale();
                RefreshNativeResourcePoints();
            }

            private NativeMiniMapMark BindNativeMiniMapMark(GameObject root, string key)
            {
                string prefix = "/" + key;
                Transform Find(string path) => path == prefix ? root.transform : root.transform.Find(path.Substring(prefix.Length + 1));
                var supports = miniMapUiData.components.Where(value => value.panel == key).ToArray();
                var states = supports.Where(value => value.type is "MiniMapActiveSwitcherSupport" or
                    "MiniMapWorldStageSwitcherSupport" or "MiniMapActiveByNPCVisibleSupporter" or "MapEntityTipDotNodeLinker")
                    .Select(value => (value.type, OfficialMainlineUiCatalog.BindObjectStates(root, value.fields, Find))).ToArray();
                var sizes = supports.Where(value => value.type == "MinimapMarkKeepSizeObjSupport")
                    .Select(value =>
                    {
                        Transform content = Find(value.fields.mMyContent);
                        return (content, content.localScale, value.fields.mDefaultZoomThreshold);
                    }).ToArray();

                return new NativeMiniMapMark { Root = root, StateSupports = states, SizeSupports = sizes };
            }

            // MiniMapKeepSizeHandler.GetScale / MinimapKeepSizeObjHelper.Zoom.
            private void RefreshNativeMiniMapMarkScale()
            {
                foreach (var mark in nativeMiniMapMarks.Values)
                {
                    foreach (var support in mark.SizeSupports)
                    {
                        Vector3 scale = support.OriginalScale;
                        if (fullMiniMapController != null)
                        {
                            float threshold = FullMiniMapSettings.MarkZoomThreshold > 0
                                ? FullMiniMapSettings.MarkZoomThreshold : support.DefaultThreshold;
                            if (MiniMapKeepSizeHandler.TryGetMarkScale(fullMiniMapController.MiniMapCamera.orthographicSize,
                                fullMiniMapController.mySizeMin, fullMiniMapController.mySizeMax, threshold, out float zoomScale))
                                scale = Vector3.one * zoomScale;
                        }
                        support.Content.localScale = scale;
                    }
                }
            }
        }
    }
}
