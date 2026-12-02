using System;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap12Labels
{
    public class MapRegionLimitStatusRefreshProviderForLevel : IMapRegionLimitStatusRefreshProvider
    {
        private readonly RegionLevelRefresh refresh = new RegionLevelRefresh();
        public IMap12LabelServices Services { get; set; }
        public MapRegionLimitType RegionLimitType => MapRegionLimitType.Level;

        public void Init(MapRegionInfo region, MultiLanguageText text, Action onRefresh) =>
            refresh.Start(() => region.LimitLevel, text, onRefresh,
                handler => Services.Player.OnLevelUpdate += handler,
                handler =>
                {
                    if (Services.Player != null) Services.Player.OnLevelUpdate -= handler;
                });

        void IDisposable.Dispose() => refresh.Dispose();
    }
}
