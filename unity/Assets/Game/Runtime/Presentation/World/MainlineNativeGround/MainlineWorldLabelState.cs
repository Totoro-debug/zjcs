using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Presentation.World
{
    public abstract class MainlineWorldLabelState<TStatus, TSubRank> where TStatus : struct, Enum
    {
        private IMainlineWorldLabelState state;
        private Func<int, TSubRank> subRankValue;
        private Func<int, TStatus> statusValue;
        private int[] regions, progressOrder;
        private TStatus[] statuses;
        private List<int> progress;

        public int Level { get; private set; }
        public TSubRank SubRank { get; private set; }
        public long CombatRating { get; private set; }
        public event Action<int> OnLevelUpdate;
        public event Action<long, long> OnCombatRatingChanged;
        public event Action<int, List<int>> OnWorldMapProgressUpdate;
        public event Action<int, int, TStatus, TStatus> OnMapStatusUpdate;

        protected void InitializeLabelState(IMainlineWorldLabelState source, IEnumerable<int> regionOrder,
            bool progressIndexedByRegion, Func<int, TStatus> getStatus, Func<int, TSubRank> getSubRank)
        {
            state = source;
            statusValue = getStatus;
            subRankValue = getSubRank;
            regions = regionOrder.ToArray();
            progressOrder = progressIndexedByRegion ? Enumerable.Range(0, regions.Length).ToArray() : regions;
            Level = state.PlayerLevel;
            SubRank = subRankValue(state.PlayerSubRank);
            CombatRating = state.PlayerCombatRating;
            statuses = progressOrder.Select(statusValue).ToArray();
            progress = progressOrder.Select(state.GetRegionProgress).ToList();
        }

        protected int RegionCount => statuses.Length;
        protected TStatus SavedRegionStatus(int id) => statuses[id];

        protected void RefreshLabelState(int mapId, Action beforeLevel = null, Action beforeRegions = null)
        {
            if (beforeLevel != null)
            {
                SubRank = subRankValue(state.PlayerSubRank);
                beforeLevel();
            }
            int level = state.PlayerLevel;
            if (level != Level)
            {
                Level = level;
                OnLevelUpdate?.Invoke(level);
            }
            if (beforeLevel == null) SubRank = subRankValue(state.PlayerSubRank);
            long rating = state.PlayerCombatRating;
            if (rating != CombatRating)
            {
                long previous = CombatRating;
                CombatRating = rating;
                OnCombatRatingChanged?.Invoke(previous, rating);
            }
            beforeRegions?.Invoke();

            foreach (int id in regions)
            {
                TStatus next = statusValue(id), previous = statuses[id];
                if (EqualityComparer<TStatus>.Default.Equals(next, previous)) continue;
                statuses[id] = next;
                OnMapStatusUpdate?.Invoke(mapId, id, previous, next);
            }
            var nextProgress = progressOrder.Select(state.GetRegionProgress).ToList();
            if (progress.SequenceEqual(nextProgress)) return;
            progress = nextProgress;
            OnWorldMapProgressUpdate?.Invoke(mapId, progress);
        }
    }
}
