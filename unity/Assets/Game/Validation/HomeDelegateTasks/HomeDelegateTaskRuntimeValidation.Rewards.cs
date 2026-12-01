using System.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;

public static partial class HomeDelegateTaskRuntimeValidation
{
    static void CheckRewardPreviews(OfflineHomeDelegateTaskData data)
    {
        var preview = new OfflineHomeDelegateTaskRewardPreview(data);
        var value = preview.Read(19000, 38, 2);
        Require(value[1].FixedCount == 2400 && value[18].FixedCount == 150
            && value[8200].ProbabilityCount == 4, "Actual Unity float preview retains original delegate scaling and possible quantities");
        var challenges = OfficialDailyChallengeCatalog.LoadDefault();
        var actual = challenges.PreviewBossDifficultyRewards(209, 0);
        Require(actual.Count == 3 && actual[3006] == 100 && actual[3007] == 1 && actual[23] == 1,
            "The existing original challenge catalog uses the shared preview without changing its fixed rewards");
        actual = challenges.PreviewBossDifficultyRewards(212, 0);
        Require(actual.Count == 3 && actual[23] == 1 && actual[106] == 1 && actual[3025] == 60,
            "The second existing original challenge keeps its fixed counts");
        actual = challenges.PreviewBossDifficultyRewards(226, 0);
        Require(actual.Count == 2 && actual[23] == 2 && actual[106] == 3,
            "The third existing original challenge keeps its fixed counts");
        actual = OfficialChallengeRewardPreview.Read(new[] { challenges.FindRewardRule(65250) });
        Require(actual.Count == 6 && actual.All(item => item.Value == 0),
            "Existing possible-only challenge rewards keep hidden quantities after extraction");
        Require(challenges.BossDifficulties.All(tier => {
            var projected = challenges.PreviewBossDifficultyRewards(tier.ActivityId, tier.Difficulty);
            var awarded = challenges.ResolveBossDifficultyRewards(tier.ActivityId, tier.Difficulty, 9182)
                .GroupBy(item => item.ItemId).ToDictionary(group => group.Key, group => group.Sum(item => item.Count));
            return projected.Count == awarded.Count && projected.All(item => awarded[item.Key] == item.Value);
        }), "Every existing deterministic boss tier preview still agrees with its real reward resolver");
    }
}
