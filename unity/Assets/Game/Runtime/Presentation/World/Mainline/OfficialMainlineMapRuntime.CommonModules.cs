using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.World;
using Zjcs.Official.World;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime : IMapCommonModules
    {
        public IMapCommonModules CommonModules => this;
        bool IMapCommonModules.IsReady => IsOpen && mainlineSharedWorld?.IsReady == true && mainlineSharedLoading == null
            && (nativeWorldCamera == null || nativeWorldCamera.IsReady);
        public IMapRegionModule RegionMap { get { RequireCommonModules(); return regions; } }
        public IMapRegionLevelModule RegionLevels { get { RequireCommonModules(); return regions; } }
        public IMapRegionUnlockModule RegionUnlocks { get { RequireCommonModules(); return regions; } }
        public IMapEntityModule Statues { get { RequireCommonModules(); return statueEntities; } }
        public IMapEntityModule Mechanisms { get { RequireCommonModules(); return mechanismEntities; } }
        public IMapEntityModule Ores { get { RequireCommonModules(); return oreEntities; } }
        public IMapEntityModule Gatherables { get { RequireCommonModules(); return gatherableEntities; } }
        public IMapDestinyExplorationModule DestinyExploration { get { RequireCommonModules(); return exploration; } }

        private CommonEntityModule statueEntities, mechanismEntities, oreEntities, gatherableEntities;

        private void InitializeCommonEntityModules()
        {
            statueEntities = new CommonEntityModule(this, entity => MapModuleEntityKinds.IsStatue(entity.TypeId));
            mechanismEntities = new CommonEntityModule(this, entity =>
                MapModuleEntityKinds.IsMechanism(entity.TypeId, entity.EntityClassId) || puzzleModule?.Contains(entity.PlacementId) == true);
            oreEntities = new CommonEntityModule(this, entity => MapModuleEntityKinds.IsOre(entity.TypeId));
            gatherableEntities = new CommonEntityModule(this, entity => MapModuleEntityKinds.IsGatherable(entity.TypeId));
        }

        private void RequireCommonModules()
        {
            if (!IsOpen) throw new InvalidOperationException("The common map modules require an open map session.");
        }

        // The same template handles every entity category. Live state comes from
        // the restored map and puzzle session; interaction follows normal input.
        private sealed class CommonEntityModule : IMapEntityModule
        {
            private readonly OfficialMainlineMapRuntime host;
            private readonly Func<Map10RuntimeEntity, bool> contains;
            public CommonEntityModule(OfficialMainlineMapRuntime host, Func<Map10RuntimeEntity, bool> contains)
            { this.host = host; this.contains = contains; }

            public IReadOnlyList<MapModuleEntityState> ReadEntities()
            {
                host.RequireCommonModules();
                var projection = host.CreateEntityPresentation();
                return host.mapEntities.Values.Where(contains).OrderBy(entity => entity.PlacementId).Select(entity =>
                {
                    var presentation = host.ReadLiveEntityPresentation(projection, entity, out _);
                    var resource = host.progressionSave.Save.World.MapInteractions.FirstOrDefault(value =>
                        value.MapClassId == host.mapClassId && value.PlacementId == entity.PlacementId);
                    return new MapModuleEntityState(entity.PlacementId, entity.EntityClassId, entity.TypeId, entity.Region,
                        entity.Grid, presentation.State, presentation.Active, host.IsEntityLocked(entity), resource?.AvailableAt ?? 0);
                }).ToList().AsReadOnly();
            }

            public bool TryInteract(int placementId)
            {
                host.RequireCommonModules();
                if (!host.CommonModules.IsReady || !host.mapEntities.TryGetValue(placementId, out var entity) || !contains(entity)
                    || !host.ReadLiveEntityPresentation(host.CreateEntityPresentation(), entity, out _).Active) return false;
                return host.TryInteract(placementId);
            }
        }

        private sealed partial class OfficialMainlineRegionsModule : IMapRegionModule, IMapRegionLevelModule, IMapRegionUnlockModule
        {
            public IReadOnlyList<MapRegionState> ReadRegions()
            {
                host.RequireCommonModules();
                return regionConfigs.Values.OrderBy(region => region.Region).Select(region => new MapRegionState(
                    region.Region, region.Areas, OfficialMapProgressCalculator.CalculateRegionProgress(host.session.Definition,
                        region.Region, regionPoints.TryGetValue(region.Region, out int points) ? points : 0),
                    IsPublicRegion(region.Region))).ToList().AsReadOnly();
            }

            public int? RegionAt(MapGridPoint grid)
            {
                host.RequireCommonModules();
                if (!OfficialMapNavigationView.TryGetCell(host.session.Definition.Navigation, grid.X, grid.Y, out int area, out _)) return null;
                return regionConfigs.Values.SingleOrDefault(region => region.Areas.Contains(area))?.Region;
            }

            public MapRegionLevel ReadLevel(int region)
            {
                host.RequireCommonModules();
                var config = regionConfigs[region];
                return new MapRegionLevel(config.Level, config.SubRank);
            }

            public MapRegionUnlockState ReadUnlock(int region)
            {
                host.RequireCommonModules();
                var config = regionConfigs[region];
                return new MapRegionUnlockState(config.AccessibleConditionId, config.LimitLevel,
                    IsRegionConditionMet(region), host.progression.Player.Level >= config.LimitLevel);
            }
        }

        private sealed partial class OfficialMainlineExplorationModule : IMapDestinyExplorationModule
        {
            public MapDestinyExplorationState ReadState()
            {
                host.RequireCommonModules();
                // Maps without the original exploration UI have no executable
                // entry. Avoid constructing an unsupported region/spawner context.
                if (!SupportsExploration) return new MapDestinyExplorationState(false, 0,
                    host.progressionSave.Save.World.Exploration.TotalCount, ExploreService.DailyCount(ExploreNow));
                return new MapDestinyExplorationState(ExploreService.CanExplore(ExploreContext()), ExploreService.MaxTimes(ExploreNow),
                    host.progressionSave.Save.World.Exploration.TotalCount, ExploreService.DailyCount(ExploreNow));
            }

            public bool TryOpenConfirmation(int times)
            {
                host.RequireCommonModules();
                if (!host.CommonModules.IsReady || !host.CanRequestMapNavigation || !SupportsExploration || exploreWindows.Count != 0
                    || times < 1 || times > ExploreService.MaxTimes(ExploreNow) || !ExploreService.CanExplore(ExploreContext())) return false;
                ShowExploreConfirm(times);
                return exploreWindows.Count != 0;
            }

            private bool SupportsExploration => host.MapProfile.HasNativeUi
                && ExploreService.Catalog.Data.spawners.Any(value => value.mapClassId == host.mapClassId);
        }
    }
}
