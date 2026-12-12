using System;
using System.Collections;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMapRootPresentation;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private MainlineSharedWorld mainlineSharedWorld;
        private MainlineSharedWorldStateModule mainlineSharedState;
        private object mainlineSharedPlayer;
        private object mainlineSharedPartInfo;
        private IEnumerator mainlineSharedLoad;
        private Coroutine mainlineSharedLoading;

        private void InitializeMainlineSharedWorld()
        {
            if (avatar == null || worldCamera == null || mainlineSharedWorld != null)
                throw new InvalidOperationException("Start one original shared world after initializing the map player and camera.");
            var catalog = Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog");
            mainlineSharedWorld = new MainlineSharedWorld(catalog, mapClassId, mapClassId * 2L);
            mainlineSharedLoad = mainlineSharedWorld.LoadClient(OriginalRegionStatus, mapClassId * 2L + 1);
            mainlineSharedLoading = StartCoroutine(LoadMainlineSharedWorld());
        }

        // Follow the original PlayerMap fallback for maps with one supported
        // status. Mixed maps consume the saved goddess/public-region records.
        private int OriginalRegionStatus(int region)
        {
            if (mainlineSharedPartInfo == null)
            {
                var type = mainlineSharedWorld.Assemblies.CommonType("MapInfoManager");
                mainlineSharedPartInfo = type.GetMethod("GetMapPartInfo").Invoke(
                    type.GetProperty("Instance").GetValue(null), new object[] { mapClassId });
            }
            int status = regions.IsPublicRegion(region) ? 2 : 1;
            var originalStatus = Enum.ToObject(mainlineSharedWorld.Assemblies.CommonType("MapRegionStatus"), status);
            bool supported = (bool)mainlineSharedPartInfo.GetType().GetMethod("RegionStatusSupported")
                .Invoke(mainlineSharedPartInfo, new[] { originalStatus });
            return supported ? status : Convert.ToInt32(NativeMap14SharedPrefabs.Get(mainlineSharedPartInfo, "MapDefaultRegionStatus"));
        }

        private IEnumerator LoadMainlineSharedWorld()
        {
            // Cached native loads may complete synchronously. Let StartCoroutine
            // publish its handle before this iterator can clear it in finally.
            yield return null;
            bool completed = false;
            try
            {
                while (mainlineSharedLoad.MoveNext()) yield return mainlineSharedLoad.Current;
                (mainlineSharedLoad as IDisposable)?.Dispose();
                mainlineSharedLoad = null;
                mainlineSharedState = new MainlineSharedWorldStateModule(mainlineSharedWorld,
                    progressionSave.Save, mapClassId, 1,
                    map => map == mapClassId ? regions.regionPoints : miniMapSnapshots.ReadRegionPoints(map));
                mainlineSharedPlayer = mainlineSharedState.Player;
                SynchronizeOriginalMapEntities();
                if (mapGridVisibility != null)
                    NativeMapRootVisibilitySnapshot.Restore(mainlineSharedWorld, mapGridVisibility.Snapshot());
                mainlineSharedState.StartClient(navigation.currentGrid.X, navigation.currentGrid.Y);
                groundLifecycle.SharedWorldReady();
                BindOpeningIslandCamera();
                while (nativeWorldCamera != null && !nativeWorldCamera.IsReady) yield return null;
                fastKillRadar = new MainlineFastKillRadar(this);
                RefreshGatheringDisplays();
                tracking = new MainlineMapTracking(this);
                hud.UpdateWorldLabels();
                mapLifecycle.EntryReady(MapEntryPhase.SharedWorldReady);
                completed = true;
            }
            finally
            {
                mainlineSharedLoading = null;
                if (!completed) DisposeMainlineSharedWorld();
            }
        }

        private void SynchronizeOriginalMapEntities()
        {
            if (mainlineSharedWorld?.IsLoaded != true) return;
            if (mapClassId == 14 && !roadblockSourceValidated)
            {
                ValidateRoadblocksAgainstOriginalMapData();
                roadblockSourceValidated = true;
            }
            var presentation = CreateEntityPresentation();
            var states = mapEntities.ToDictionary(pair => pair.Key,
                pair =>
                {
                    var entity = pair.Value;
                    var state = ReadLiveEntityPresentation(presentation, entity, out var waterState);
                    var grid = waterState?.Grid ?? entity.Grid;
                    return new MainlineSharedEntityState(entity.EntityClassId, state.State, grid.X, grid.Y,
                        MapModuleEntityKinds.IsGatherable(entity.TypeId) && state.Active, !IsEntityLocked(entity),
                        !state.Active && (localSave.completedEntityPlacements.Contains(entity.PlacementId) || IsMapLogicEntityDestroyed(entity.PlacementId)));
                });
            if (mainlineSharedState != null)
                mainlineSharedState.Publish(progressionSave.Save, states, regions.regionPoints, OriginalRegionStatus,
                    navigation.currentGrid.X, navigation.currentGrid.Y);
        }

        private void DisposeMainlineSharedWorld()
        {
            DisposeNativeStoryNpcs();
            DisposeGatheringDisplays();
            tracking?.Dispose(); tracking = null;
            if (mainlineStoryPlayableScope) { mainlineStoryPlayableScope.Dispose(); Destroy(mainlineStoryPlayableScope); mainlineStoryPlayableScope = null; }
            fastKillRadar?.Dispose(); fastKillRadar = null;
            var loading = mainlineSharedLoading;
            mainlineSharedLoading = null;
            if (loading != null) StopCoroutine(loading);
            try { (mainlineSharedLoad as IDisposable)?.Dispose(); }
            finally
            {
                mainlineSharedLoad = null;
                try { mainlineSharedWorld?.Dispose(); }
                finally
                {
                    mainlineSharedWorld = null;
                    nativeStoryComparison = null;
                    roadblockSourceValidated = false;
                    mainlineSharedState?.Dispose();
                    mainlineSharedState = null;
                    mainlineSharedPlayer = null;
                    mainlineSharedPartInfo = null;
                }
            }
        }
    }
}
