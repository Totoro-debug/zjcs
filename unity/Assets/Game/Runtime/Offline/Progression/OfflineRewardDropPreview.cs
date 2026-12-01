using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;

namespace Zjcs.Offline.Progression
{
    // Common.RewardRuleInfoParser.GetRewardDropInfosByRuleList, after the
    // caller selects the original conditional branch. This never rolls awards.
    public static class OfflineRewardDropPreview
    {
        public sealed class Rule
        {
            public float Percent;
            public IReadOnlyList<int> IdList, WeightList, LevelCountId, SubRankCountId;
            public IReadOnlyList<float> CountList;
        }
        public struct Drop
        {
            public long FixedCount, ProbabilityCount;
            public long MaxCount => FixedCount + ProbabilityCount;
            public bool IsProbability => ProbabilityCount > 0;
        }

        public static IReadOnlyDictionary<int, Drop> Read(IEnumerable<Rule> rules, int level = -1, int subRank = 0,
            Func<int, int, float> levelNumber = null)
        {
            var all = new Dictionary<int, Drop>();
            foreach (var rule in rules ?? Array.Empty<Rule>()) {
                if (rule == null || rule.Percent == 0f) continue;
                int total = 0;
                for (int i = 0; i < rule.IdList.Count; i++) total = unchecked(total + rule.WeightList[i]);
                if (total == 0) continue;
                var current = new Dictionary<int, Drop>();
                for (int i = 0; i < rule.IdList.Count; i++) {
                    int id = rule.IdList[i], weight = rule.WeightList[i];
                    float count = rule.CountList[i];
                    if (weight <= 0 || count <= 0f) continue;
                    if (rule.LevelCountId != null && rule.LevelCountId.Count > i) {
                        if (levelNumber == null) throw new InvalidOperationException("Bind the original level-number owner.");
                        count *= levelNumber(rule.LevelCountId[i], level >= 0 ? level : 0);
                    }
                    if (rule.SubRankCountId != null && rule.SubRankCountId.Count > i) {
                        if (levelNumber == null) throw new InvalidOperationException("Bind the original subrank-number owner.");
                        count *= levelNumber(rule.SubRankCountId[i], subRank);
                    }
                    bool probability = rule.Percent * weight / total < 1f;
                    int whole = (int)count;
                    if (current.TryGetValue(id, out var value)) {
                        if (value.IsProbability) value.ProbabilityCount = Math.Max(value.MaxCount, whole);
                        else if (probability) {
                            value.ProbabilityCount = Math.Max(value.MaxCount, whole);
                            value.FixedCount = 0;
                        }
                        else value.FixedCount = Math.Max(value.FixedCount, whole);
                    }
                    else if (probability) value.ProbabilityCount = whole;
                    else value.FixedCount = whole;
                    current[id] = value;
                }
                foreach (var item in current) {
                    all.TryGetValue(item.Key, out var value);
                    value.FixedCount = unchecked(value.FixedCount + item.Value.FixedCount);
                    value.ProbabilityCount = unchecked(value.ProbabilityCount + item.Value.ProbabilityCount);
                    all[item.Key] = value;
                }
            }
            return new ReadOnlyDictionary<int, Drop>(all);
        }

        public static IReadOnlyDictionary<int, long> FixedCounts(IReadOnlyDictionary<int, Drop> drops)
            => new ReadOnlyDictionary<int, long>((drops ?? throw new ArgumentNullException(nameof(drops)))
                .ToDictionary(item => item.Key, item => item.Value.IsProbability ? 0 : item.Value.FixedCount));

        // Common.LevelNumberParser.GetNumber/GetNumberDouble: zero-based level
        // indexing, end clamps, and the original double-to-float conversion.
        public static float LevelNumber(IReadOnlyList<double> values, int level)
        {
            if (values == null || values.Count == 0) throw new ArgumentException("Bind the original level-number row.");
            return (float)values[level < 0 ? 0 : level >= values.Count ? values.Count - 1 : level];
        }
    }
}
