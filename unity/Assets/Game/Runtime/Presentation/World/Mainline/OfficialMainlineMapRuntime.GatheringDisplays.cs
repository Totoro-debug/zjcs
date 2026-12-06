using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMap14EntityLifecycle;
using Zjcs.Offline.World.NativeMap14EntityRadar;
using Zjcs.Official.EntityRadar;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.World.Map13EntityVisibilityViews;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private GatheringDisplayServices gatheringDisplayServices;
        private readonly Dictionary<int, GatheringDisplay> gatheringDisplays = new Dictionary<int, GatheringDisplay>();
        private sealed class GatheringDisplay
        {
            public NativeMap14SharedViewEntity Data;
            public NativeMyEntityBinding Binding;
            public GameObject View;
        }

        private void RefreshGatheringDisplays()
        {
            if (mainlineSharedWorld?.IsReady != true) return;
            if (gatheringDisplayServices == null)
            {
                GetMainlinePlayableScope();
                gatheringDisplayServices = new GatheringDisplayServices(this);
            }
            var originals = new Dictionary<int, object>();
            foreach (object original in ((IDictionary)NativeMap14SharedPrefabs.Get(mainlineSharedWorld.Root.Container, "EntityDict")).Values)
            {
                int placement = mainlineSharedWorld.GetPlacementId(NativeMap14SharedPrefabs.Get(original, "Id"));
                if (mapEntities.TryGetValue(placement, out var entity) && MapModuleEntityKinds.IsGatherable(entity.TypeId))
                    originals.Add(placement, original);
            }
            foreach (var entry in gatheringDisplays.ToArray())
                if (!originals.TryGetValue(entry.Key, out var original) || !ReferenceEquals(entry.Value.Data.Original, original))
                    ReleaseGatheringDisplay(entry.Key);
            foreach (var entry in originals)
            {
                if (gatheringDisplays.ContainsKey(entry.Key)) continue;
                var host = entityView.FindEntityObject(entry.Key);
                bool active = host.activeSelf;
                host.SetActive(false);
                var container = new GameObject("OriginalGatheringEntity");
                container.transform.SetParent(host.transform, false); container.SetActive(false);
                var owner = container.AddComponent<Zjcs.Official.EntityLifecycle.MyEntity>();
                var binding = container.AddComponent<NativeMyEntityBinding>();
                var data = new NativeMap14SharedViewEntity(mainlineSharedWorld.Assemblies, entry.Value);
                BindGatheringPresentationQueries(data);
                var template = GatheringCatalog.Template(mapClassId, data.ClassId);
                var prefab = Resources.Load<GameObject>("World/MapModules/GatheringModels/" + template.ModelPath.Replace("/", "__"));
                if (!prefab) throw new InvalidOperationException("Original gathering display is missing: " + template.ModelPath);
                var view = Instantiate(prefab, container.transform, false);
                foreach (var driver in view.GetComponentsInChildren<ECViewDriver>(true))
                {
                    driver.ServiceProvider = gatheringDisplayServices;
                    driver.ClientVisibilitySupporterFactory = new ConstantClientVisibilitySupporterFactory();
                }
                gatheringDisplays.Add(entry.Key, new GatheringDisplay { Data = data, Binding = binding, View = container });
                host.SetActive(true); container.SetActive(true);
                owner.Bind(null, data, false); owner.MyStart();
                host.SetActive(active);
            }
        }

        private void BindGatheringPresentationQueries(NativeMap14SharedViewEntity data)
        {
            object Component(string type) => data.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(data.Original, new object[] { mainlineSharedWorld.Assemblies.CommonType(type) });
            var source = Component("EntitySourceComponent");
            var ownership = NativeMap14SharedPrefabs.Get(source, "Ownership");
            var sourceQuery = new Map13EntitySourceQuery {
                Entity = data, EntitySourceType = (EcEntitySourceType)Convert.ToInt32(NativeMap14SharedPrefabs.Get(source, "EntitySourceType")),
                CreateTime = (DateTime?)NativeMap14SharedPrefabs.Get(source, "CreateTime"),
                Ownership = ownership == null ? null : new Map13OwnershipData {
                    Type = (EntityOwnershipType)Convert.ToInt32(NativeMap14SharedPrefabs.Get(ownership, "Type")),
                    OwnerId = (long)NativeMap14SharedPrefabs.Get(ownership, "OwnerId") }
            };
            var interaction = Component("EntityPlayerInteractionComponent");
            data.BindAdditionalComponent(sourceQuery);
            data.BindAdditionalComponent(new Map13EntityInteractionQuery {
                mEntSrcComp = sourceQuery,
                IsInteractionUnique = (bool)NativeMap14SharedPrefabs.Get(interaction, "IsInteractionUnique"),
                IsInteractionByOther = (bool)NativeMap14SharedPrefabs.Get(interaction, "IsInteractionByOther"),
                InteractingPlayerIdSet = new HashSet<long>((HashSet<long>)NativeMap14SharedPrefabs.Get(interaction, "InteractingPlayerIdSet"))
            });
            // The original gathering templates request no client visibility
            // handlers. Placement activity and fog are supplied by the map host.
            data.BindAdditionalComponent(new Map13VisibilityData());
        }

        private void ReleaseGatheringDisplay(int placement)
        {
            if (!gatheringDisplays.TryGetValue(placement, out var display)) return;
            display.Binding.Owner.End(null); display.Binding.Owner.Remove(null); display.Binding.Owner.OnGameObjectPoolReset();
            display.Data.Dispose(); Destroy(display.View); gatheringDisplays.Remove(placement);
        }

        private void DisposeGatheringDisplays()
        {
            foreach (int placement in gatheringDisplays.Keys.ToArray()) ReleaseGatheringDisplay(placement);
            gatheringDisplayServices?.Dispose();
            gatheringDisplayServices = null;
        }

        private sealed class GatheringDisplayServices : Map13PresentationServices, IServiceProvider, IECViewInjection,
            IECViewMapRootLifetime, IEcEntityBufferEventHandleModule, IDisposable
        {
            private readonly OfficialMainlineMapRuntime host;
            private readonly NativeMap14RadarRemovalEvents removal;
            private readonly Dictionary<object, NativeMap14SharedViewEntity> otherViews = new Dictionary<object, NativeMap14SharedViewEntity>();
            public GatheringDisplayServices(OfficialMainlineMapRuntime host)
            {
                this.host = host;
                var shared = host.mainlineSharedWorld.Assemblies;
                var type = shared.Shared.GetType("MeManager", true);
                var manager = type.GetProperty("Instance", System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static
                    | System.Reflection.BindingFlags.FlattenHierarchy).GetValue(null);
                var map = NativeMap14SharedPrefabs.Get(manager, "MapData");
                removal = new NativeMap14RadarRemovalEvents(shared, NativeMap14SharedPrefabs.Get(map, "RemoveEntityEvent"), Wrap);
            }
            private NativeMap14SharedViewEntity Wrap(object original)
            {
                var display = host.gatheringDisplays.Values.FirstOrDefault(v => ReferenceEquals(v.Data.Original, original));
                if (display != null) return display.Data;
                if (!otherViews.TryGetValue(original, out var value))
                    otherViews.Add(original, value = new NativeMap14SharedViewEntity(host.mainlineSharedWorld.Assemblies, original));
                return value;
            }
            public void Dispose()
            {
                removal.Dispose();
                foreach (var value in otherViews.Values) value.Dispose();
                otherViews.Clear();
            }
            public override long PlayerId => Convert.ToInt64(NativeMap14SharedPrefabs.Get(host.mainlineSharedPlayer, "Id"));
            public override DateTime GetDateTime() => DateTime.UtcNow;
            public bool Destroying => false;
            public object GetService(Type type) => type.IsInstanceOfType(this) ? this : null;
            public void Inject(object value)
            {
                if (value is ECWorldStageView stage) stage.EcEntityBufferEventHandleModule = this;
                if (value is ECMapControllerEntityRadarSupportView radar) radar.RemovalEvents = removal;
                if (value is ECPlayableSupporterView playable)
                { playable.MyPlayableManager = host.mainlineStoryPlayableScope.Manager; playable.ServiceProvider = this; }
            }
            public IDisposable Subscribe<T>(ECViewEntityData entity, Action<T> callback) where T : IEcEntityBufferEventContext =>
                ((NativeMap14SharedViewEntity)entity).Stage.Subscribe((Action<EntityWorldStageUpdateEventMessage>)(object)callback);
        }
    }
}
