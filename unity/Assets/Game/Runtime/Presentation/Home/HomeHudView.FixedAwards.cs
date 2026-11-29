using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeAwardUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        internal void ShowFixedAwards(IReadOnlyList<WishAmount> rewards)
        {
            if (rewards == null || rewards.Count == 0) return;
            EnsureNativeCartOwner();
            var items = rewards.Where(item => item != null && item.Count > 0).Select(item => new AwardData
            {
                Catalog = GetBedAwards(),
                AwardId = item.ItemId,
                Amount = item.Count
            }).ToList();
            if (items.Count > 0) nativeCartWindows.ShowAwardPanel(items);
        }
    }
}
