using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Original rule inputs shared by preview and persisted delegate rewards.
    // Only Initialize changes a detached refresh candidate; reading never draws.
    public sealed class OfflineHomeDelegateTaskRewards
    {
        readonly OfflineHomeDelegateTaskData data;
        readonly Dictionary<int, OfflineRewardDropPreview.Rule> rules = new Dictionary<int, OfflineRewardDropPreview.Rule>();
        readonly Dictionary<int, double[]> numbers = new Dictionary<int, double[]>();

        public OfflineHomeDelegateTaskRewards(OfflineHomeDelegateTaskData data)
        {
            this.data = data ?? throw new ArgumentNullException(nameof(data));
            foreach (int id in data.Tasks.SelectMany(task => task.CopyOriginalRow()["RewardRuleId"].Values<int>()).Distinct()) {
                var branches = data.CopyRewardBranches(id);
                if (branches.Count != 1 || (int)branches[0]["Order"] != -1 || branches[0]["Condition"].Type != JTokenType.Null)
                    throw new NotSupportedException("Review expanded delegate preview branches before selection.");
                var row = branches[0];
                var rule = new OfflineRewardDropPreview.Rule { Percent = (float)row["Percent"],
                    IdList = row["IdList"].Values<int>().ToArray(), WeightList = row["WeightList"].Values<int>().ToArray(),
                    CountList = row["CountList"].Values<float>().ToArray(),
                    LevelCountId = (row["LevelCountId"] as JArray)?.Values<int>().ToArray(),
                    SubRankCountId = (row["SubRankCountId"] as JArray)?.Values<int>().ToArray() };
                rules.Add(id, rule);
                foreach (int number in (rule.LevelCountId ?? Array.Empty<int>()).Concat(rule.SubRankCountId ?? Array.Empty<int>()))
                    if (!numbers.ContainsKey(number)) numbers.Add(number, data.CopyLevelNumber(number)["Nums"].Values<double>().ToArray());
            }
            foreach (var task in data.Tasks) {
                var row = task.CopyOriginalRow();
                if (((JObject)row["Reward"]).Count > 0) throw new NotSupportedException("Review newly fixed delegate rewards.");
                if ((row["RewardRuleIdWithProbability"] as JArray)?.Count > 0)
                    throw new NotSupportedException("Review newly possible-only delegate preview rules.");
            }
        }

        public IReadOnlyDictionary<int, OfflineRewardDropPreview.Drop> Preview(int taskClassId, int level, int subRank)
        {
            var row = data.Task(taskClassId).CopyOriginalRow();
            var ids = (row["RewardRuleId"] as JArray)?.Values<int>() ?? Array.Empty<int>();
            return OfflineRewardDropPreview.Read(ids.Select(id => rules[id]), level, subRank,
                (id, index) => OfflineRewardDropPreview.LevelNumber(numbers[id], index));
        }

        public sealed class Snapshot
        {
            public Dictionary<int, long> Reward = new Dictionary<int, long>();
            public Dictionary<int, long> RewardWithProbability = new Dictionary<int, long>();
        }

        public Snapshot Generate(int taskClassId, int level, int subRank, Func<long, long> next)
        {
            if (next == null) throw new ArgumentNullException(nameof(next));
            var snapshot = new Snapshot();
            var row = data.Task(taskClassId).CopyOriginalRow();
            foreach (int id in (row["RewardRuleId"] as JArray)?.Values<int>() ?? Array.Empty<int>()) {
                var source = data.CopyRewardBranches(id)[0];
                var rule = rules[id];
                // Every selected delegate has percent=1, no guarantee and an
                // integral base quantity. Do not invent future server branches.
                if (rule.Percent != 1f || ((JArray)source["IndexMininum"])?.Count > 0
                    || !string.IsNullOrEmpty((string)source["RecordSharedId"])
                    || rule.IdList.Count != rule.WeightList.Count || rule.IdList.Count != rule.CountList.Count
                    || rule.WeightList.Any(weight => weight < 0)
                    || rule.CountList.Any(count => float.IsNaN(count) || float.IsInfinity(count)
                        || count < 0 || count - (int)count >= 1E-05f))
                    throw new NotSupportedException("Review expanded delegate reward generation: " + id);
                long total = rule.WeightList.Sum(weight => (long)weight);
                if (total <= 0) continue;
                long draw = next(total);
                if (draw < 0 || draw >= total) throw new ArgumentOutOfRangeException(nameof(next));
                int index = 0;
                while (draw >= rule.WeightList[index]) draw -= rule.WeightList[index++];
                float amount = rule.CountList[index];
                // GameUtilsHandler.ScaleByLevelNumber: integral base counts
                // truncate AFTER the original float level/subrank multipliers.
                if (rule.LevelCountId != null && rule.LevelCountId.Count > index && rule.LevelCountId[index] > 0)
                    amount *= OfflineRewardDropPreview.LevelNumber(numbers[rule.LevelCountId[index]], level);
                if (rule.SubRankCountId != null && rule.SubRankCountId.Count > index && rule.SubRankCountId[index] > 0)
                    amount *= OfflineRewardDropPreview.LevelNumber(numbers[rule.SubRankCountId[index]], subRank);
                if (float.IsNaN(amount) || float.IsInfinity(amount) || amount < 0 || amount >= int.MaxValue)
                    throw new InvalidOperationException("Invalid delegate reward quantity: " + id);
                int count = (int)amount;
                if (count == 0) continue;
                int itemId = rule.IdList[index];
                snapshot.Reward.TryGetValue(itemId, out long previous);
                snapshot.Reward[itemId] = checked(previous + count);
            }
            return snapshot;
        }

        public void Initialize(OfflineHomeDelegateTaskRefresh.State candidate, int level, int subRank)
        {
            if (candidate == null) throw new ArgumentNullException(nameof(candidate));
            if (candidate.Tasks.Any(task => task.AdditionParams.ContainsKey("RandomRewardTaskParam")))
                throw new InvalidOperationException("A saved delegate reward must never be regenerated.");
            long random = candidate.RandomState;
            var snapshots = candidate.Tasks.Select(task => Generate(task.TaskClassId, level, subRank,
                bound => OfflineTransactionRandom.Next(ref random, bound))).ToArray();
            // Compute all snapshots first. Failure retains both the candidate's
            // original random state and every existing instance parameter.
            for (int i = 0; i < snapshots.Length; i++)
                OfflineTaskParameters.Write(candidate.Tasks[i].AdditionParams, "RandomRewardTaskParam", snapshots[i]);
            candidate.RandomState = random;
        }
    }
}
