using System.Collections.Generic;
using Zjcs.Offline.World;

namespace Zjcs.Presentation.World
{
    // These ports borrow the active map session. They never own a second save,
    // world, reward service or input loop.
    public interface IMapCommonModules
    {
        bool IsReady { get; }
        IMapRegionModule RegionMap { get; }
        IMapRegionLevelModule RegionLevels { get; }
        IMapRegionUnlockModule RegionUnlocks { get; }
        IMapEntityModule Statues { get; }
        IMapEntityModule Mechanisms { get; }
        IMapEntityModule Ores { get; }
        IMapEntityModule Gatherables { get; }
        IMapDestinyExplorationModule DestinyExploration { get; }
    }

    public interface IMapRegionModule
    {
        IReadOnlyList<MapRegionState> ReadRegions();
        int? RegionAt(MapGridPoint grid);
    }

    public interface IMapRegionLevelModule
    {
        MapRegionLevel ReadLevel(int region);
    }

    public interface IMapRegionUnlockModule
    {
        MapRegionUnlockState ReadUnlock(int region);
    }

    public interface IMapEntityModule
    {
        IReadOnlyList<MapModuleEntityState> ReadEntities();
        // Queues the existing movement/interaction flow, including its native UI.
        bool TryInteract(int placementId);
    }

    public interface IMapDestinyExplorationModule
    {
        MapDestinyExplorationState ReadState();
        bool TryOpenConfirmation(int times);
    }

    public sealed class MapRegionState
    {
        public int Region { get; }
        public IReadOnlyList<int> Areas { get; }
        public int Progress { get; }
        public bool IsPublic { get; }
        public MapRegionState(int region, IEnumerable<int> areas, int progress, bool isPublic)
        {
            Region = region;
            Areas = new List<int>(areas).AsReadOnly();
            Progress = progress;
            IsPublic = isPublic;
        }
    }

    public sealed class MapRegionLevel
    {
        public int Level { get; }
        public int SubRank { get; }
        public MapRegionLevel(int level, int subRank) { Level = level; SubRank = subRank; }
    }

    public sealed class MapRegionUnlockState
    {
        public int AccessibleConditionId { get; }
        public int LimitLevel { get; }
        public bool ConditionMet { get; }
        public bool LevelMet { get; }
        public bool CanEnter => ConditionMet && LevelMet;
        public MapRegionUnlockState(int conditionId, int limitLevel, bool conditionMet, bool levelMet)
        {
            AccessibleConditionId = conditionId;
            LimitLevel = limitLevel;
            ConditionMet = conditionMet;
            LevelMet = levelMet;
        }
    }

    public sealed class MapModuleEntityState
    {
        public int PlacementId { get; }
        public int EntityClassId { get; }
        public int TypeId { get; }
        public int Region { get; }
        public MapGridPoint Grid { get; }
        public int State { get; }
        public bool Active { get; }
        public bool Locked { get; }
        public long AvailableAt { get; }
        public MapModuleEntityState(int placementId, int entityClassId, int typeId, int region,
            MapGridPoint grid, int state, bool active, bool locked, long availableAt)
        {
            PlacementId = placementId; EntityClassId = entityClassId; TypeId = typeId;
            Region = region; Grid = grid; State = state; Active = active;
            Locked = locked; AvailableAt = availableAt;
        }
    }

    public sealed class MapDestinyExplorationState
    {
        public bool CanExplore { get; }
        public int MaximumTimes { get; }
        public int TotalCount { get; }
        public int DailyCount { get; }
        public MapDestinyExplorationState(bool canExplore, int maximumTimes, int totalCount, int dailyCount)
        {
            CanExplore = canExplore; MaximumTimes = maximumTimes;
            TotalCount = totalCount; DailyCount = dailyCount;
        }
    }
}
