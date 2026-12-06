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
            private NativeMiniMapMarkPool markPool;

            // MiniMapMarkManager.CreateMark / MiniMapEntityMark.GetEntityMarkPos.
            public void RefreshNativeMiniMapMarks()
            {
                if (!host.MapProfile.HasNativeUi || miniMapUiData?.minimapMarkBindings == null || minimapCamera == null) return;
                markPool ??= new NativeMiniMapMarkPool(this);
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
                    if (!active)
                    {
                        if (nativeMiniMapMarks.Remove(entity.PlacementId, out var inactiveMark))
                            markPool.Return(binding.key, inactiveMark);
                        continue;
                    }
                    if (!nativeMiniMapMarks.TryGetValue(entity.PlacementId, out var mark))
                    {
                        mark = markPool.Borrow(binding.key, minimapCamera.transform.parent);
                        mark.Root.name = binding.key + "_" + binding.placementId;
                        nativeMiniMapMarks.Add(entity.PlacementId, mark);
                    }
                    Vector3 position = host.navigation.GridToWorld(entity.Grid);
                    mark.Root.transform.localPosition = new Vector3(position.x + binding.offset.x, position.y + binding.offset.y, 0);
                    bool selected = !miniMapFilters.TryGetValue(binding.key, out bool filter) || filter;
                    mark.Root.SetActive(selected && (fullMiniMapPanel == null || fullMiniMapClassId == host.mapClassId));
                    foreach (var support in mark.StateSupports)
                    {
                        support.Switcher.SetState(support.Type switch
                        {
                            "MiniMapActiveSwitcherSupport" => completed ? 1 : 0,
                            "MiniMapWorldStageSwitcherSupport" => state,
                            "MiniMapActiveByNPCVisibleSupporter" => 1,
                            _ => 0
                        });
                    }
                }
                RefreshNativeMiniMapMarkScale();
                RefreshNativeResourcePoints();
            }

            private void DisposeNativeMiniMapMarks()
            {
                foreach (var mark in nativeMiniMapMarks.Values)
                {
                    if (mark.Root == null) continue;
                    mark.Root.SetActive(false);
                    Destroy(mark.Root);
                }
                nativeMiniMapMarks.Clear();
                markPool?.Clear();
                markPool = null;
            }

            private sealed class NativeMiniMapMarkPool : MiniMapMarkPool<NativeMiniMapMark>
            {
                private readonly OfficialMainlineMiniMapModule module;

                public NativeMiniMapMarkPool(OfficialMainlineMiniMapModule module) => this.module = module;

                protected override GameObject GetRoot(NativeMiniMapMark mark) => mark.Root;

                protected override NativeMiniMapMark CreateMark(string path, Transform parent)
                {
                    var prefab = Resources.Load<GameObject>(module.host.NativeUiResource("") + path);
                    var root = Instantiate(prefab, parent, false);
                    root.SetActive(false);
                    try
                    {
                        SetLayerRecursively(root, 30);
                        return module.BindNativeMiniMapMark(root, path);
                    }
                    catch
                    {
                        Destroy(root);
                        throw;
                    }
                }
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
