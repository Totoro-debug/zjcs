using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap14Labels
{
    // Retain the original MonoScript binding and adapt the map's label services.
    public class MapRegionDescItemUI : WorldRegionDescriptionView
    {
        public IMap14LabelServices Services { get; set; }

        [Header("区域强度表现")]
        [SerializeField] private MapRegionStrengthDisplayUI mRegionStrengthDisplayUI;

        private MapRegionInfo mRegionCfg;
        protected override int? ConfiguredRegion => mRegionCfg?.Region;
        protected override bool IsTeamMember => Services.IsTeamMember;
        protected override string RegionNameKey => Services.GetRegionNameKey(mRegionCfg.ClassId, mRegionCfg.Region);
        protected override int RegionLevel => mRegionCfg.Level;
        protected override object CompactCombatRating() => Services.CompactNumber(mRegionCfg.CombatRating);

        protected override void ConfigureRegion()
        {
            mRegionCfg = Services.GetRegion(mMapClassId, mRegion);
            mRegionStrengthDisplayUI.Init(mRegionCfg);
        }

        protected override void SubscribePlayer()
        {
            IMap14LabelPlayer player = Services.Player;
            if (player == null) return;
            BindPlayer<MapRegionStatus>(handler => player.OnWorldMapProgressUpdate += handler,
                handler => player.OnWorldMapProgressUpdate -= handler,
                handler => player.OnMapStatusUpdate += handler,
                handler => player.OnMapStatusUpdate -= handler);
        }

        protected override int ReadProgress() => Services.CalcWorldMapRegionProgress(mMapClassId, mRegion,
            Services.Player.GetWorldMapRegionProgress(mMapClassId, mRegion));

        protected override bool IsPublicRegion() => Services.Player.RegionIsActived(mMapClassId, mRegion);

        protected override bool IsPrivateRegion() =>
            Services.Player.GetMapRegionStatus(mRegionCfg.ClassId, mRegionCfg.Region) == MapRegionStatus.Private;
    }
}
