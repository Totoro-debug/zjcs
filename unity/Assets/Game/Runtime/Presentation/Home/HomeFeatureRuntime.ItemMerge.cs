using System;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.ItemMergeUI;
using Zjcs.Official.HomeConditions;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        // The live window and the transaction candidate use the same current
        // tables and actual furniture/map owners. Successful saves replace Save,
        // so the live projection always follows the profile accessor.
        public (OfflineItemMergeViewLimits Limits, IHomeConditionPlayer Player) CreateItemMergeConditions(
            OfflineItemMergeAssets assets, Action<string> unsupported)
        {
            if (!assets) throw new ArgumentNullException(nameof(assets));
            var configuration = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
            var current = new OfflineHomeConditionPlayer(configuration, () => profile.Save,
                HasFurnitureForSkin, mapConditionProgress: MapRegionProgress);
            var functions = new OfflineHomeFunctionLimits(configuration, partnerCatalog.Conditions, () => current);
            var limits = new OfflineItemMergeViewLimits(configuration, functions, assets.Data.FunctionType,
                save => new OfflineHomeConditionPlayer(configuration, () => save,
                    HasFurnitureForSkin, mapConditionProgress: MapRegionProgress), unsupported);
            return (limits, current);
        }
    }
}
