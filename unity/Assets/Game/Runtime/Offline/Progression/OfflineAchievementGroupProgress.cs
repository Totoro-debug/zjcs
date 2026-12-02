using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Offline.Progression
{
    // Common compact sequential reward checkpoint; feature catalogs validate
    // their own group membership and exact generated index bounds.
    [Serializable]
    public sealed class OfflineAchievementGroupProgress
    {
        public int GroupId;
        public int CanRewardsMaxIndex = -1, GotRewardMaxIndex = -1;
        public static bool IsValid(List<OfflineAchievementGroupProgress> records)
            => records != null && records.Count <= 4095
                && records.All(row => row != null && row.GroupId > 0 && row.GroupId <= 4095
                    && row.CanRewardsMaxIndex >= -1 && row.CanRewardsMaxIndex <= 1048575
                    && row.GotRewardMaxIndex >= -1 && row.GotRewardMaxIndex <= 1048575)
                && records.Select(row => row.GroupId).Distinct().Count() == records.Count;
    }
}
