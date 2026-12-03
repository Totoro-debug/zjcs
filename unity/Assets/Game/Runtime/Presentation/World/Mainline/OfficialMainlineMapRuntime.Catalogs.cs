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

        private class MapEntityMount
        {
            protected readonly OfficialMainlineMapRuntime Host;
            protected MapEntityMount(OfficialMainlineMapRuntime host) => Host = host;

            public static MapEntityMount Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                12 => new MountainEntityMount(host),
                13 => new MarshEntityMount(host),
                14 => new DragonEntityMount(host),
                _ => new MapEntityMount(host)
            };

            public void Initialize()
            {
                var source = MainlineMapEntityRestore.LoadEntityCatalog(Host.MapProfile);
                var origin = Host.session.Definition.Navigation.Origin;
                var gridOrigin = new Vector2(origin.X, origin.Y);
                BindPrefabCatalog();
                BindMapVisuals(gridOrigin);
                Host.entityView.Initialize(source, Host.entityRoot, gridOrigin, Host.worldCamera, Host.mapClassId);
                Host.entityView.EntitySelected += Host.navigation.OnEntitySelected;
            }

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

        private sealed class MountainEntityMount : MapEntityMount
        {
            public MountainEntityMount(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void BindMapVisuals(Vector2 origin) => Host.InitializeMap12SteleEntities(origin);
        }

        private sealed class MarshEntityMount : MapEntityMount
        {
            public MarshEntityMount(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void BindMapVisuals(Vector2 origin) => Host.InitializeMap13TreeEntities(origin);
        }

        private sealed class DragonEntityMount : MapEntityMount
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
