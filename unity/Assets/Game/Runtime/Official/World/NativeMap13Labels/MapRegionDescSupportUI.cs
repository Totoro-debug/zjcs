using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap13Labels
{
    public class MapRegionDescSupportUI : MapUIBase
    {
        [Header("区域描述Ui"), SerializeField] private MapRegionDescItemUI mMapRegionDescItemUI;
        private bool mInited;

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            RegionLabelLifecycle.InitializeDescriptionAtPosition(ref mInited, this, Services.QueryRegion,
                region => mMapRegionDescItemUI.Init(Services.MapClassId, region));
        }
    }
}
