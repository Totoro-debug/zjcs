using System;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World;
using Zjcs.Offline.World.MapGridVisibility;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfflineMapGridVisibility mapGridVisibility;
        private OfficialMainlineGridFog gridFog;
        private MainlineVisibilitySource visibilitySource;

        private class MainlineVisibilitySource : OfficialMainlineModule
        {
            protected MainlineVisibilitySource(OfficialMainlineMapRuntime host) : base(host) { }

            public static MainlineVisibilitySource Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                13 => new MarshVisibilitySource(host),
                _ => new MainlineVisibilitySource(host)
            };

            public Func<Pos2d, int> ReadRegions(OfflineMapGridVisibility.Configuration config,
                OfflineMapGridVisibility.BodyConfiguration bodies)
            {
                PrepareConfiguration(config);
                var nav = host.session.Definition.Navigation;
                if (config.mapClassId != host.mapClassId || config.size?.Length != 2
                    || config.size[0] != nav.Width || config.size[1] != nav.Height
                    || config.characterClassId != nav.CharacterId)
                    throw new InvalidDataException("Map visibility inputs differ from the active ground.");
                var placements = host.session.Definition.Entities.ToDictionary(e => e.Id);
                if (bodies.entities.Length != placements.Count || bodies.entities.Any(e => !placements.TryGetValue(e.placementId, out var p)
                    || p.EntityId != e.classId || p.Grid[0] != e.transform.Pos.X || p.Grid[1] != e.transform.Pos.Y))
                    throw new InvalidDataException("Map visibility placement source differs from the active map.");
                return CreateRegionQuery(config);
            }

            protected virtual void PrepareConfiguration(OfflineMapGridVisibility.Configuration config) { }

            protected virtual Func<Pos2d, int> CreateRegionQuery(OfflineMapGridVisibility.Configuration config)
            {
                var areas = new System.Collections.Generic.Dictionary<int, int>();
                foreach (var region in host.regions.regionConfigs.Values)
                    foreach (int area in region.Areas) areas[area] = region.Region;
                var nav = host.session.Definition.Navigation;
                return p => OfficialMapNavigationView.TryGetCell(nav, p.X, p.Y, out int area, out _)
                    && areas.TryGetValue(area, out int region) ? region : -1;
            }
        }

        private sealed class MarshVisibilitySource : MainlineVisibilitySource
        {
            public MarshVisibilitySource(OfficialMainlineMapRuntime host) : base(host) { }

            // Preserve the legacy Map13 source and save contract.
            protected override void PrepareConfiguration(OfflineMapGridVisibility.Configuration config) =>
                config.characterClassId = 3001;

            protected override Func<Pos2d, int> CreateRegionQuery(OfflineMapGridVisibility.Configuration config)
            {
                if (config.manifest != "871_156598" || config.viewRange != 5 || config.regions?.Length != 106)
                    throw new InvalidDataException("Original Map13 visibility configuration is unbound.");
                var labels = MainlineRegionGridData.Load<Map13LabelData>("Map13/Native/region-label-data", 13, "871_156598", 106);
                return p => labels.QueryRegion(p.X, p.Y);
            }
        }

        private void InitializeSharedMapVisibility(Action initializeGroundAfterVisibility = null)
        {
            if (MapProfile.GridVisibilityResource == null) return;
            RestoreMapVisibility(MainlineMapLocalSaveFile.ReadVisibility(localSave, mapClassId));
            initializeGroundAfterVisibility?.Invoke();
            AttachMapGridFog();
            SaveLocalProgress();
        }

        private void RestoreMapVisibility(byte[] saved)
        {
            bool reattach = gridFog != null;
            gridFog?.Dispose(); gridFog = null;
            var config = JsonUtility.FromJson<OfflineMapGridVisibility.Configuration>(Resources.Load<TextAsset>(MapProfile.GridVisibilityResource).text);
            var bodies = JsonUtility.FromJson<OfflineMapGridVisibility.BodyConfiguration>(Resources.Load<TextAsset>(MapProfile.GridBodiesResource).text);
            visibilitySource ??= MainlineVisibilitySource.Create(this);
            Func<Pos2d, int> regionAt = visibilitySource.ReadRegions(config, bodies);
            var publicRegions = progressionSave.Save.World.ActivatedGoddessRegions.Where(r => r.MapClassId == mapClassId).Select(r => r.Region);
            mapGridVisibility?.Dispose();
            mapGridVisibility = new OfflineMapGridVisibility(config, bodies, new Pos2d(navigation.currentGrid.X, navigation.currentGrid.Y),
                saved, publicRegions, regionAt, id => mapEntities.TryGetValue(id, out var entity)
                    && entityView.FindEntityObject(id) is GameObject view && view != null && view.activeSelf
                    && !localSave.completedEntityPlacements.Contains(id) && !IsMapLogicEntityDestroyed(id),
                localSave.exploredEntityPlacements,
                id => new Pos2d(mapEntities[id].Grid.X, mapEntities[id].Grid.Y));
            if (reattach) AttachMapGridFog();
        }

        private void AttachMapGridFog()
        {
            if (mapGridVisibility == null || MapProfile.GridFogResource == null) return;
            gridFog?.Dispose();
            gridFog = OfficialMainlineGridFog.Create(mapRoot, worldCamera, Resources.Load<GameObject>(MapProfile.GridFogResource),
                session.Definition.Navigation, mapGridVisibility, () => new Pos2d(navigation.currentGrid.X, navigation.currentGrid.Y));
        }

        private void SnapshotMapVisibility()
        {
            if (mapGridVisibility == null) return;
            mapGridVisibility.MovePlayer(new Pos2d(navigation.currentGrid.X, navigation.currentGrid.Y));
            localSave.exploredEntityPlacements = mapGridVisibility.ExploredEntityIds;
            MainlineMapLocalSaveFile.WriteVisibility(localSave, mapClassId, mapGridVisibility.Snapshot());
        }

        private void DisposeMapVisibility()
        {
            gridFog?.Dispose(); gridFog = null;
            mapGridVisibility?.Dispose(); mapGridVisibility = null;
        }
    }
}
