using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World.NativeEnvironment;
using Zjcs.Offline.World.NativePartition;
using Zjcs.Official.World.NativeEnvironment;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeTerrain;
using Zjcs.Official.World.NativeTerrain.Common;
using TerrainRegionStatus = Zjcs.Official.World.NativeTerrain.Common.MapRegionStatus;
namespace Zjcs.Presentation.World
{
    public interface IMainlineWorldGroundState : IMainlineWorldLabelState
    {
        Vector3 PlayerWorldPosition { get; }
        int GetRegionGoddessId(int region);
        void UnlockAllRegionPositions(int region);
    }
    public sealed class MainlineWorldEnvironment : IMapEnvironmentServices<MapGroundRoot, MapEnvData>,
        IPartitionWorldContext<TerrainRegionStatus>
    {
        private readonly IMainlineWorldGroundState state;
        private readonly MainlineRegionGridData data;
        private readonly int[] regions;
        private readonly bool progressBeforeActivation;
        private readonly List<TerrainRegionStatus> statuses;
        private List<int> progress;

        public MapGroundRoot MapGroundRoot { get; }
        public MapEnvData EnvironmentData { get; }
        public int MapClassId => data.mapClassId;
        public int CurrentRegion => QueryRegion(PosToGrid(PlayerWorldPosition));
        public Vector3 PlayerWorldPosition => state.PlayerWorldPosition;
        public event Action<int, List<int>> OnWorldMapProgressUpdate;
        public event Action<int, int, TerrainRegionStatus, TerrainRegionStatus> OnMapStatusUpdate;

        public MainlineWorldEnvironment(MapGroundRoot root, MapEnvData config, IMainlineWorldGroundState state,
            MainlineRegionGridData data, IEnumerable<int> regions, bool progressBeforeActivation)
        {
            MapGroundRoot = root;
            EnvironmentData = config;
            this.state = state;
            this.data = data;
            this.regions = regions.ToArray();
            this.progressBeforeActivation = progressBeforeActivation;
            IEnumerable<int> initialOrder = progressBeforeActivation ? Enumerable.Range(0, this.regions.Length) : this.regions;
            statuses = initialOrder.Select(Status).ToList();
            progress = initialOrder.Select(state.GetRegionProgress).ToList();
        }

        private TerrainRegionStatus Status(int region) => state.IsPublicRegion(region)
            ? TerrainRegionStatus.Public : TerrainRegionStatus.Private;
        public List<TerrainRegionStatus> GetCurrentMapStatus() => statuses;
        public int GetMapRegionGoddessId(int mapClassId, int region) => mapClassId == MapClassId ? state.GetRegionGoddessId(region) : 0;
        public int GetWorldMapRegionProgress(int mapClassId, int region) => mapClassId == MapClassId
            && (progressBeforeActivation || HasRegion(region)) ? state.GetRegionProgress(region) : 0;
        public bool WorldMapRegionCleared(int mapClassId, int region, int value) => mapClassId == MapClassId && value != 0
            && (HasRegion(region) ? data.maxProgress[region] == 0 || value >= data.maxProgress[region] : progressBeforeActivation);
        private bool HasRegion(int region) => region >= 0 && region < data.maxProgress.Length;
        public Pos2d PosToGrid(Vector3 position)
        {
            Vector2Int cell = data.WorldToGrid(position);
            return new Pos2d(cell.x, cell.y);
        }

        public int QueryRegion(Pos2d position) => data.QueryRegion(position.X, position.Y);
        public void UnlockAllRegionPositions(int mapClassId, int region)
        {
            if (mapClassId == MapClassId) state.UnlockAllRegionPositions(region);
        }

        public void Refresh()
        {
            if (progressBeforeActivation) PublishProgress(Enumerable.Range(0, regions.Length));
            foreach (int id in regions)
            {
                TerrainRegionStatus next = Status(id), previous = statuses[id];
                if (next == previous) continue;
                statuses[id] = next;
                OnMapStatusUpdate?.Invoke(MapClassId, id, previous, next);
            }
            if (!progressBeforeActivation) PublishProgress(regions);
        }

        private void PublishProgress(IEnumerable<int> order)
        {
            List<int> next = order.Select(state.GetRegionProgress).ToList();
            if (progress.SequenceEqual(next)) return;
            progress = next;
            OnWorldMapProgressUpdate?.Invoke(MapClassId, progress);
        }
    }

}
