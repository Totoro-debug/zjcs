using System.Collections.Generic;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Preview never consumes randomness or replaces a saved instance reward.
    public sealed class OfflineHomeDelegateTaskRewardPreview
    {
        readonly OfflineHomeDelegateTaskRewards rewards;
        public OfflineHomeDelegateTaskRewardPreview(OfflineHomeDelegateTaskData data)
            { rewards = new OfflineHomeDelegateTaskRewards(data); }
        public IReadOnlyDictionary<int, OfflineRewardDropPreview.Drop> Read(int taskClassId, int level, int subRank)
            => rewards.Preview(taskClassId, level, subRank);
    }
}
