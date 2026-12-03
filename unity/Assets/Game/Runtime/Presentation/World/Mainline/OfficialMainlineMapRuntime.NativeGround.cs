using System;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.World.NativeMap12;
using Zjcs.Presentation.World.NativeMap13;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private GroundLifecycle groundLifecycle;
        private MainlineNativeGround configuredNativeGround;
        private MainlinePartitionWorldView partitionGround;
        private OfflineMainlineSave partitionObservedSave;
        private bool refreshPartitionOnSave;
        private bool revealPartitionOnGoddess;
        private float configuredNativeGroundRefreshAt;

        private class GroundLifecycle
        {
            protected readonly OfficialMainlineMapRuntime Host;

            protected GroundLifecycle(OfficialMainlineMapRuntime host) => Host = host;

            public static GroundLifecycle Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                12 => new MountainGroundLifecycle(host),
                13 => new MarshGroundLifecycle(host),
                14 => new DragonGroundLifecycle(host),
                _ when host.MapProfile.NativeGroundLabelResource != null => new ConfiguredGroundLifecycle(host),
                _ => new GroundLifecycle(host)
            };

            public GameObject CreateGroundPrefab(GameObject prefab)
            {
                if (!UsesGroundPrefab) return null;
                var terrain = Instantiate(prefab, Host.mapRoot, false);
                terrain.name = "Map" + Host.mapClassId + "Terrain";
                return terrain;
            }

            public void Initialize(GameObject terrain)
            {
                MountBeforeVisibility(terrain);
                Host.InitializeSharedMapVisibility(MountAfterVisibility);
            }

            public void SharedWorldReady() => MountAfterSharedWorld();

            public void Dispose()
            {
                ReleaseBeforeRadar();
                Host.fastKillRadar?.Dispose();
                Host.fastKillRadar = null;
                ReleaseBeforeVisibility();
                Host.mainlineEntityPrefabFactory?.Dispose();
                Host.mainlineEntityPrefabFactory = null;
                Host.DisposeMapVisibility();
                ReleaseMapVisuals();
                Host.CleanMainlineStoryPlayables();
                Host.mainlineStoryPlayableScope?.Dispose();
                Host.mainlineStoryPlayableScope = null;
                ReleaseAfterVisibility();
            }

            protected virtual bool UsesGroundPrefab => true;
            protected virtual void MountBeforeVisibility(GameObject terrain) => Host.regions.InitializeFog(terrain.transform);
            protected virtual void MountAfterVisibility() { }
            protected virtual void MountAfterSharedWorld() { }
            protected virtual void ReleaseBeforeRadar() { }
            protected virtual void ReleaseBeforeVisibility() { }
            protected virtual void ReleaseMapVisuals() { }
            protected virtual void ReleaseAfterVisibility() { }
        }

        private abstract class NativeGroundLifecycle : GroundLifecycle
        {
            protected NativeGroundLifecycle(OfficialMainlineMapRuntime host) : base(host) { }
            protected override bool UsesGroundPrefab => false;
            protected override void MountBeforeVisibility(GameObject terrain) { }
        }

        private sealed class MountainGroundLifecycle : NativeGroundLifecycle
        {
            public MountainGroundLifecycle(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void MountBeforeVisibility(GameObject terrain) => Host.InitializeNativeMap12();
            protected override void ReleaseBeforeRadar() => Host.DisposePartitionGround<OfficialMap12NativeWorldView>();
        }

        private sealed class MarshGroundLifecycle : NativeGroundLifecycle
        {
            public MarshGroundLifecycle(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void MountAfterVisibility() => Host.InitializeNativeMap13();
            protected override void ReleaseMapVisuals()
            {
                Host.map13Trees?.Dispose();
                Host.map13Trees = null;
            }

            protected override void ReleaseAfterVisibility()
            {
                Host.DisposePartitionGround<OfficialMap13NativeWorldView>();
                Host.map13NavigationSession = null;
            }
        }

        private sealed class DragonGroundLifecycle : NativeGroundLifecycle
        {
            public DragonGroundLifecycle(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void MountAfterSharedWorld() => Host.InitializeNativeMap14();
            protected override void ReleaseBeforeVisibility() => Host.DisposeNativeMap14();
        }

        private sealed class ConfiguredGroundLifecycle : NativeGroundLifecycle
        {
            public ConfiguredGroundLifecycle(OfficialMainlineMapRuntime host) : base(host) { }
            protected override void MountBeforeVisibility(GameObject terrain) => Host.InitializeConfiguredNativeGround();
            protected override void ReleaseBeforeVisibility()
            {
                Host.configuredNativeGround?.Dispose();
                Host.configuredNativeGround = null;
            }
        }

        private void RefreshConfiguredNativeGround()
        {
            if (configuredNativeGround == null || Time.unscaledTime < configuredNativeGroundRefreshAt) return;
            configuredNativeGroundRefreshAt = Time.unscaledTime + 0.25f;
            configuredNativeGround.Refresh();
        }
        private void InitializeConfiguredNativeGround()
        {
            var source = Resources.Load<TextAsset>(MapProfile.NativeGroundLabelResource);
            var data = source ? JsonUtility.FromJson<Zjcs.Official.World.NativeMap14Labels.Map14LabelData>(source.text) : null;
            if (data == null || data.mapClassId != mapClassId || data.regions.Length != MapProfile.RegionCount)
                throw new InvalidOperationException("Original native ground region data is not bound.");
            var shared = Zjcs.Presentation.World.NativeMap12.OfficialMap12NativeWorldAssets.Load();
            SetNativeWorldPose(map11WorldViewSource.cameraZ);
            var prefab = Resources.Load<GameObject>(MapProfile.NativeGroundPrefabResource);
            if (!prefab) throw new InvalidOperationException("Original configured native ground prefab is not bound.");
            configuredNativeGround = new MainlineNativeGround(mapRoot, prefab, worldCamera,
                new MainlineNativeGroundState(this), data, shared.EnvironmentData, shared.Pipeline, shared.Font,
                region => progressionSave.Save.Player.UnlockedMapClassIds.Contains(mapClassId));
        }

        private void SetNativeWorldPose(float cameraZ)
        {
            Vector3 position = avatar.transform.position;
            worldCamera.transform.position = new Vector3(position.x, position.y, cameraZ);
            // Original world character attachments use the Object sorting layer.
            foreach (Renderer renderer in avatar.GetComponentsInChildren<Renderer>(true))
                renderer.sortingLayerName = "Object";
        }

        private void MountPartitionGround(Func<MainlineNativeGroundState, MainlinePartitionWorldView> create,
            bool refreshOnSave = true, bool revealOnGoddess = true)
        {
            if (partitionGround)
                throw new InvalidOperationException("The current map already owns a partition ground.");
            partitionGround = create(new MainlineNativeGroundState(this));
            refreshPartitionOnSave = refreshOnSave;
            revealPartitionOnGoddess = revealOnGoddess;
            partitionObservedSave = progressionSave.Save;
        }

        private void RefreshPartitionAfterSave()
        {
            if (!partitionGround || !refreshPartitionOnSave || ReferenceEquals(partitionObservedSave, progressionSave.Save))
                return;
            partitionGround.RefreshState();
            partitionObservedSave = progressionSave.Save;
        }

        private void UnlockNativeGroundRegion(Vector3 worldPosition)
        {
            if (revealPartitionOnGoddess && partitionGround)
                partitionGround.UnlockRegion(worldPosition);
            configuredNativeGround?.UnlockRegion(worldPosition);
        }

        private void DisposePartitionGround<T>() where T : MainlinePartitionWorldView
        {
            if (partitionGround is not T view)
                return;
            partitionGround = null;
            partitionObservedSave = null;
            view.Dispose();
        }

        private sealed class MainlineNativeGroundState : IMap12NativeWorldState, IMap13NativeWorldState
        {
            private readonly OfficialMainlineMapRuntime host;

            public MainlineNativeGroundState(OfficialMainlineMapRuntime host) { this.host = host; }
            public Vector3 PlayerWorldPosition => host.avatar.transform.position;
            public int PlayerLevel => host.progression.Player.Level;
            public int PlayerSubRank => host.progression.Player.SubRank;
            public long PlayerCombatRating => host.progression.EvaluateProps(
                DateTimeOffset.UtcNow.ToUnixTimeSeconds()).CombatRating;
            public bool IsPublicRegion(int region) => host.regions.IsPublicRegion(region);
            public int GetRegionProgress(int region) => host.regions.regionPoints.TryGetValue(region, out int points)
                ? points : 0;
            public void UnlockAllRegionPositions(int region)
            {
                host.mapGridVisibility?.UnlockRegion(region);
                host.SaveLocalProgress();
            }
            public int GetRegionGoddessId(int region) => host.mapEntities.Values
                .SingleOrDefault(entity => entity.Region == region && entity.TypeId == 202)?.PlacementId ?? 0;
        }

    }
}
