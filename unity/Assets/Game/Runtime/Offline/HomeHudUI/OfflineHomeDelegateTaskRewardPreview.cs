using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Original rule preview only. A preview is not a generated reward parameter
    // and never changes the ledger, RNG, inventory or task completion state.
    public sealed class OfflineHomeDelegateTaskRewardPreview
    {
        readonly OfflineHomeDelegateTaskData data;
        readonly Dictionary<int, OfflineRewardDropPreview.Rule> rules = new Dictionary<int, OfflineRewardDropPreview.Rule>();
        readonly Dictionary<int, double[]> numbers = new Dictionary<int, double[]>();

        public OfflineHomeDelegateTaskRewardPreview(OfflineHomeDelegateTaskData data)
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

        public IReadOnlyDictionary<int, OfflineRewardDropPreview.Drop> Read(int taskClassId, int level, int subRank)
        {
            var row = data.Task(taskClassId).CopyOriginalRow();
            var ids = (row["RewardRuleId"] as JArray)?.Values<int>() ?? Array.Empty<int>();
            return OfflineRewardDropPreview.Read(ids.Select(id => rules[id]), level, subRank,
                (id, index) => OfflineRewardDropPreview.LevelNumber(numbers[id], index));
        }
    }
}
