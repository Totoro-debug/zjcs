using System;
using UnityEngine;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.Home
{
    public sealed partial class DailyDungeonResultItemIconAdapter : MonoBehaviour
    {
        private static OfficialCharacterAssetCatalog itemAssets;
        private static DailyDungeonRewardAssetCatalog rewardAssets;

        public void Configure(HomeFeatureRuntime host, int itemId, long count)
        {
            ConfigureCore(host, itemId, count, true, false);
        }

        public void ConfigurePreview(HomeFeatureRuntime host, int itemId, long count)
        {
            ConfigureCore(host, itemId, count, false, true);
        }

        private void ConfigureCore(HomeFeatureRuntime host, int itemId, long count,
            bool showCount, bool allowZeroCount)
        {
            if (host == null) throw new ArgumentNullException(nameof(host));
            if (itemId <= 0 || count < 0 || (!allowZeroCount && count == 0))
                throw new ArgumentOutOfRangeException(nameof(itemId));

            rewardAssets ??= DailyDungeonRewardAssetCatalog.LoadDefault();
            DailyDungeonRewardAssetCatalog.Item item = rewardAssets.Find(itemId);
            if (item == null)
                throw new InvalidOperationException("Official daily dungeon reward binding is missing: " + itemId);
            itemAssets ??= OfficialCharacterAssetCatalog.LoadDefault();
            ConfigureVisuals(item.sprite, itemAssets.FindQualityBackgroundSprite(item.quality),
                item.itemType, count, showCount, item.canOverlap);
        }
    }
}
