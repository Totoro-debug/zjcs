using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Official.World;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMainlineUiCatalog nativeUi;
        private OfficialMainlineUiCatalog NativeUi => nativeUi ??= new OfficialMainlineUiCatalog(MapProfile);
        private OfficialMainlineInteractionCatalog interactionCatalog;
        private OfficialMainlineInteractionCatalog Interactions => interactionCatalog ??= OfficialMainlineInteractionCatalog.Load(mapClassId);

        private OfficialMainlineEntitiesModule entitiesModule;

        private class OfficialMainlineEntitiesModule : OfficialMainlineModule
        {
            protected OfficialMainlineMapRuntime Host => host;
            protected OfficialMainlineEntitiesModule(OfficialMainlineMapRuntime host) : base(host) { }

            public static OfficialMainlineEntitiesModule Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                12 => new MountainEntityMount(host),
                13 => new MarshEntityMount(host),
                14 => new DragonEntityMount(host),
                _ => new OfficialMainlineEntitiesModule(host)
            };

            public void Initialize()
            {
                var source = MainlineMapEntityRestore.LoadEntityCatalog(Host.MapProfile);
                var origin = Host.session.Definition.Navigation.Origin;
                var gridOrigin = new Vector2(origin.X, origin.Y);
                BindPrefabCatalog();
                BindMapVisuals(gridOrigin);
                var originalVisual = Host.entityView.NativeVisualFactory;
                Host.entityView.NativeVisualFactory = (info, owner) => MapModuleEntityKinds.IsGatherable(info.TypeId)
                    || (originalVisual?.Invoke(info, owner) ?? false);
                Host.entityView.Initialize(source, Host.entityRoot, gridOrigin, Host.worldCamera, Host.mapClassId);
                Host.entityView.EntitySelected += Host.navigation.OnEntitySelected;
            }

            public void Refresh()
            {
                if (Host.entityView == null || Host.localSave == null) return;
                RestoreMapState();
                var presentation = Host.CreateEntityPresentation();
                foreach (Map10RuntimeEntity entity in Host.mapEntities.Values)
                {
                    var result = Host.ReadLiveEntityPresentation(presentation, entity, out var waterState);
                    if (waterState != null)
                    {
                        PublishPosition(entity, waterState.Grid);
                        entity.Active = waterState.Spawned;
                    }
                    Host.miniMap.SetEntityPresentation(entity.PlacementId, result);
                    Host.entityView.SetEntityState(entity.PlacementId, result.State);
                    Host.entityView.SetEntityActive(entity.PlacementId, KeepRemovalActive(entity) || result.Active);
                }
                Host.puzzleModule?.SynchronizeGround();
                RefreshMapViews();
                // Remember enabled entities before a later interaction removes them.
                if (Host.mapGridVisibility != null) _ = Host.mapGridVisibility.ExploredEntityIds;
                if (Host.MapProfile.HasNativeUi) Host.miniMap.RefreshNativeMiniMapMarks();
            }

            public void PublishPosition(Map10RuntimeEntity entity, MapGridPoint position)
            {
                if (!entity.Grid.Equals(position))
                    Host.mapGridVisibility?.SetEntityPosition(entity.PlacementId,
                        new Zjcs.Official.World.NativeTerrain.Common.Pos2d(position.X, position.Y));
                entity.Grid = position;
                Host.entityView.SetEntityGrid(entity.PlacementId, position);
            }

            protected virtual void RestoreMapState() { }
            protected virtual bool KeepRemovalActive(Map10RuntimeEntity entity) => false;
            protected virtual void RefreshMapViews() { }

            protected virtual void BindPrefabCatalog()
            {
                var profile = Host.MapProfile;
                if (string.IsNullOrWhiteSpace(profile.EntityPrefabCatalogResource)) return;
                var asset = Resources.Load<ScriptableObject>(profile.EntityPrefabCatalogResource);
                if (!asset || asset is not IMainlineEntityPrefabProvider provider
                    || provider.MapClassId != Host.mapClassId || provider.SourceManifest != profile.EntityPrefabManifest)
                    throw new InvalidDataException($"Original Map{Host.mapClassId} entity prefab catalog is missing or stale.");

                Host.mainlineEntityPrefabFactory = new MainlineEntityPrefabVisualFactory(provider, Host.mapClassId);
                Host.entityView.NativeVisualFactory = (info, owner) =>
                {
                    Host.mainlineEntityPrefabFactory.Create(info.EntityClassId, owner.transform);
                    return true;
                };
            }

            protected virtual void BindMapVisuals(Vector2 origin) { }
        }

        private sealed class MountainEntityMount : OfficialMainlineEntitiesModule
        {
            public MountainEntityMount(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void BindMapVisuals(Vector2 origin) => Host.InitializeMap12SteleEntities(origin);

            protected override void RestoreMapState()
            {
                Host.SynchronizeMap12ClaimedChests();
                Host.SynchronizeMap12BuildingCompletions();
            }

            protected override void RefreshMapViews() => Host.map12SteleEntities?.Refresh();
        }

        private sealed class MarshEntityMount : OfficialMainlineEntitiesModule
        {
            public MarshEntityMount(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void BindMapVisuals(Vector2 origin) => Host.InitializeMap13TreeEntities(origin);

            protected override bool KeepRemovalActive(Map10RuntimeEntity entity) =>
                Host.localSave.completedEntityPlacements.Contains(entity.PlacementId)
                && Host.map13Trees != null && Host.map13Trees.KeepRemovalActive(entity.PlacementId);
        }

        private sealed class DragonEntityMount : OfficialMainlineEntitiesModule
        {
            public DragonEntityMount(OfficialMainlineMapRuntime host) : base(host) { }

            protected override void BindPrefabCatalog()
            {
                // Dragon Country binds its display prefabs after the original client starts.
                Host.entityView.NativeVisualFactory = (_, _) => true;
            }
        }

        private void BindNativeEntityView(Func<OfficialMap10EntityInfo, Vector2Int, GameObject, bool> create,
            Func<int, Vector2Int, bool> setGrid)
        {
            entityView.NativeVisualFactory = (info, owner) => create(info, new Vector2Int(info.Grid[0], info.Grid[1]), owner);
            entityView.NativeGridSetter = (id, grid) => setGrid(id, new Vector2Int(grid.X, grid.Y));
        }
    }
}
