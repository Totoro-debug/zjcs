using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Offline.Progression
{
    public sealed partial class OfficialDailyChallengeCatalog
    {
        public IReadOnlyDictionary<int, long> PreviewBossDifficultyRewards(int activityId, int difficulty)
        {
            var configured = Difficulty(activityId, difficulty)
                ?? throw new ArgumentOutOfRangeException(nameof(difficulty));
            return OfficialChallengeRewardPreview.Read(configured.AwardRuleIds.Select(FindRewardRule));
        }
    }

    // Original Common.RewardRuleInfoParser.GetRewardDropInfosByRuleList and
    // GetRewardDictByRuleList, with the selected already-decoded rule rows.
    // Their conditions and level/subrank multipliers are all empty in 871;
    // prepare_unity_daily_challenges.py verifies that supported input boundary.
    public static class OfficialChallengeRewardPreview
    {
        public static IReadOnlyDictionary<int, long> Read(IEnumerable<OfficialChallengeRewardRule> rules)
            => OfflineRewardDropPreview.FixedCounts(OfflineRewardDropPreview.Read(
                (rules ?? Array.Empty<OfficialChallengeRewardRule>()).Select(rule => rule == null ? null :
                    new OfflineRewardDropPreview.Rule { Percent = rule.Percent, IdList = rule.IdList,
                        WeightList = rule.WeightList, CountList = rule.CountList })));
    }
}
