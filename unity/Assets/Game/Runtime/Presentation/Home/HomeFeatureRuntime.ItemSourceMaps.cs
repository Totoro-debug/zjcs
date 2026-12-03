using UnityEngine;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        public OfflineItemSourceMapTables CreateWorkbenchMapSources()
        {
            var configuration = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
            var player = new OfflineHomeConditionPlayer(configuration, () => profile.Save,
                HasFurnitureForSkin, mapConditionProgress: MapRegionProgress);
            var limits = new OfflineHomeFunctionLimits(configuration, partnerCatalog.Conditions, () => player);
            return OfflineItemSourceMapTables.LoadWorkbench(() => profile.Save,
                (type, key) => limits.IsLimited((int)type, key),
                method => Debug.LogError("Original workbench map source: " + method));
        }
    }
}
