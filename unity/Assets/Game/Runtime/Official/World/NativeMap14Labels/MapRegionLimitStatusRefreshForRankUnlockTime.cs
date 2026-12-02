using System;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap14Labels
{
    public class MapRegionLimitStatusRefreshForRankUnlockTime : IMapRegionLimitStatusRefreshProvider
    {
        private readonly RegionUnlockTimeRefresh refresh = new RegionUnlockTimeRefresh();
        public IMap14LabelServices Services { get; set; }
        public MapRegionLimitType RegionLimitType => MapRegionLimitType.RegionUnlockTime;

        public void Init(MapRegionInfo region, ShowRemainTimeInfo countdown, Action onRefresh) =>
            refresh.Start(region.GetMapRegionUnlockTime, () => Services.Now,
                time => countdown.Init(time), () => countdown.Stop(), onRefresh);

        void IDisposable.Dispose() => refresh.Dispose();
    }
}
