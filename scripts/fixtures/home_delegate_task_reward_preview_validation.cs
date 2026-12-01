using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;

public static class DelegateRewardPreviewCheck
{
    static int checks;
    static void Require(bool value, string message)
    { if (!value) throw new Exception(message); checks++; }
    static OfflineRewardDropPreview.Rule Rule(float percent, int[] ids, int[] weights, float[] counts)
        => new OfflineRewardDropPreview.Rule { Percent = percent, IdList = ids, WeightList = weights, CountList = counts };
    public static int Run(OfflineHomeDelegateTaskData data)
    {
        var empty = OfflineRewardDropPreview.Read(null);
        Require(empty.Count == 0, "Absent rule lists yield no preview");
        var single = Rule(1, new[] { 7 }, new[] { 1 }, new[] { 3.9f });
        var read = OfflineRewardDropPreview.Read(new[] { single });
        Require(read[7].FixedCount == 3 && read[7].ProbabilityCount == 0, "Original per-candidate float counts truncate to an integer");
        var duplicate = Rule(1, new[] { 7, 7 }, new[] { 100, 0 }, new[] { 3.9f, 90f });
        read = OfflineRewardDropPreview.Read(new[] { duplicate, Rule(1, new[] { 7 }, new[] { 1 }, new[] { 4f }) });
        Require(read[7].FixedCount == 7 && read[7].ProbabilityCount == 0,
            "Zero-weight candidates are skipped and independent fixed rules add");
        read = OfflineRewardDropPreview.Read(new[] { Rule(1, new[] { 7, 7 }, new[] { 1, 1 }, new[] { 3f, 9f }) });
        Require(read[7].FixedCount == 0 && read[7].ProbabilityCount == 9,
            "Repeated weighted candidates use a maximum within a rule instead of summing quantities");
        read = OfflineRewardDropPreview.Read(new[] { single, Rule(.5f, new[] { 7 }, new[] { 1 }, new[] { 9f }) });
        Require(read[7].FixedCount == 3 && read[7].ProbabilityCount == 9 && read[7].MaxCount == 12
            && OfflineRewardDropPreview.FixedCounts(read)[7] == 0,
            "Fixed and possible amounts remain distinct; any possible component hides the numeric fixed preview");
        var zero = Rule(0, new[] { 7 }, new[] { 1 }, new[] { 9f }); zero.LevelCountId = new[] { 1 };
        Require(OfflineRewardDropPreview.Read(new[] { zero }).Count == 0,
            "Zero-percent rules stop before consulting an unbound quantity scaler");
        Require(OfflineRewardDropPreview.Read(new[] { Rule(1, new[] { 7 }, new[] { 0 }, new[] { 9f }) }).Count == 0,
            "Zero total weights yield no preview");
        read = OfflineRewardDropPreview.Read(new[] { Rule(.99999994f, new[] { 7 }, new[] { 1 }, new[] { 9f }) });
        Require(read[7].IsProbability && read[7].ProbabilityCount == 9,
            "The original float probability boundary uses less-than-one without a substitute epsilon");
        var scaled = Rule(1, new[] { 7 }, new[] { 1 }, new[] { 3.99f });
        scaled.LevelCountId = new[] { 2 }; scaled.SubRankCountId = new[] { 3 };
        var calls = new List<(int,int)>();
        read = OfflineRewardDropPreview.Read(new[] { scaled }, -5, -1, (id, level) => {
            calls.Add((id, level)); return id == 2 ? 1.5f : 2.5f;
        });
        Require(read[7].FixedCount == 14 && calls.SequenceEqual(new[] { (2, 0), (3, -1) }),
            "Quantity applies the original level then subrank float multipliers before integer truncation");
        bool failed = false;
        try { OfflineRewardDropPreview.Read(new[] { scaled }); } catch (InvalidOperationException) { failed = true; }
        Require(failed, "A required unbound original scaler cannot silently grant an unscaled preview");
        var numbers = new[] { 1.0, 1.6, 2.65 };
        Require(OfflineRewardDropPreview.LevelNumber(numbers, -1) == 1f
            && OfflineRewardDropPreview.LevelNumber(numbers, 1) == 1.6f
            && OfflineRewardDropPreview.LevelNumber(numbers, int.MaxValue) == 2.65f,
            "Original level-number indexing is zero based with lower and upper clamps");
        var preview = new OfflineHomeDelegateTaskRewardPreview(data);
        var original = preview.Read(19000, 38, 1);
        Require(original[1].FixedCount == 1500 && original[18].FixedCount == 150
            && original[8200].FixedCount == 0 && original[8200].ProbabilityCount == 4,
            "Original task 19000 has fixed gold/experience and separately marked possible item quantities");
        Require(preview.Read(19000, 999, 2)[1].FixedCount == 2400
            && preview.Read(19000, 1, 28)[1].FixedCount == 270000
            && preview.Read(19000, 1, int.MaxValue)[1].FixedCount == 270000,
            "Delegate gold follows the selected original subrank coefficients and clamps at the final entry");
        Require(original[1].FixedCount == 1500 && preview.Read(19000, 38, 1)[1].FixedCount == 1500,
            "Preview reads return independent snapshots and perform no task or random mutation");
        Require(data.Tasks.All(task => preview.Read(task.ClassId, 38, 3).Count > 0),
            "Every selected delegate has a supported original preview closure");
        return checks;
    }
}
