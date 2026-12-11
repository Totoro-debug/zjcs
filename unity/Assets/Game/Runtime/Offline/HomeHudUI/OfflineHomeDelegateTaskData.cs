using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace Zjcs.Offline.HomeHudUI
{
    // Source definitions are immutable. The transaction owner supplies actual
    // acquisition checks and persisted random draws; opening a view does neither.
    public sealed class OfflineHomeDelegateTaskData
    {
        public sealed class TaskConfig
        {
            readonly JObject original;
            internal TaskConfig(JObject original) { this.original = original; }
            public int ClassId => (int)original["ClassId"];
            public int GroupId => (int)original["GroupId"];
            public int Order => (int)original["Order"];
            public string TitleKey => $"task_{ClassId}_title";
            public string ProgressKey => $"task_{ClassId}_progress";
            public JObject CopyOriginalRow() => (JObject)original.DeepClone();
            internal JObject Acquisition() => (JObject)original["AcquestCondition"].DeepClone();
        }

        readonly Dictionary<int, TaskConfig> tasks;
        readonly Dictionary<int, JObject> conditions;
        readonly Dictionary<int, JObject[]> rewards;
        readonly Dictionary<int, JObject> levelNumbers;
        readonly KeyValuePair<int, int>[] weights;
        readonly JObject settings;
        readonly Dictionary<string, string> texts;
        public IReadOnlyList<TaskConfig> Tasks { get; }
        public string RuleTitleKey { get; }
        public IReadOnlyList<string> RuleTipKeys { get; }
        public int InitialCompleteCount => (int)settings["DelegateTaskInitCompleteCount"];
        public int RefreshCount => (int)settings["DelegateTaskRefreshCount"];
        public int MaximumCount => (int)settings["DelegateTaskMaxCount"];
        public int AddCountItemId => (int)settings["DelegateTaskAddCountItemId"];

        OfflineHomeDelegateTaskData(JObject data)
        {
            if (string.IsNullOrEmpty((string)data["manifest"]))
                throw new FormatException("Review delegate definitions for the selected source.");
            var rows = ((JArray)data["tasks"]).Cast<JObject>().ToArray();
            if (rows.Length == 0) throw new FormatException("Original delegate definitions are empty.");
            foreach (var row in rows)
                if ((int)row["TaskType"] != 6 || !(bool)row["AcceptMultiple"]
                    || !(bool)row["RepeatAccept"] || (bool)row["IsUnlimit"]
                    || (int)row["CompletedTimes"] != 1 || (int)row["Duration"] != 0)
                    throw new FormatException("Review the original delegate instance policy: " + row["ClassId"]);
            Tasks = Array.AsReadOnly(rows.Select(row => new TaskConfig(row)).ToArray());
            tasks = Tasks.ToDictionary(row => row.ClassId);
            texts = ((JArray)data["texts"]).Cast<JObject>().ToDictionary(row => (string)row["key"], row => (string)row["text"]);
            foreach (var task in Tasks)
                if (!texts.ContainsKey(task.TitleKey) || !texts.ContainsKey(task.ProgressKey))
                    throw new FormatException("Original delegate title or progress text is missing: " + task.ClassId);
            var ruleRows = ((JArray)data["ruleTips"]).Cast<JObject>().OrderBy(row => (int)row["Order"]).ToArray();
            if (ruleRows.Length < 2 || ruleRows.Any(row => (string)row["RuleKey"] != "CommissionTaskRule" || (int)row["Order"] < 0)
                || (int)ruleRows[0]["Order"] != 0 || ruleRows.GroupBy(row => (int)row["Order"]).Any(group => group.Count() != 1))
                throw new FormatException("Original delegate rule title or body order is invalid.");
            var ruleKeys = ruleRows.Select(row => $"rule_tip_CommissionTaskRule_{(int)row["Order"]}").ToArray();
            if (ruleKeys.Any(key => !texts.ContainsKey(key)))
                throw new FormatException("Original delegate rule text is missing.");
            RuleTitleKey = ruleKeys[0];
            RuleTipKeys = Array.AsReadOnly(ruleKeys.Skip(1).ToArray());
            conditions = ((JArray)data["conditions"]).Cast<JObject>().ToDictionary(row => (int)row["ClassId"]);
            var rewardRows = ((JArray)data["rewardRules"]).Cast<JObject>().ToArray();
            if (rewardRows.GroupBy(row => ((int)row["Id"], (int)row["Order"])).Any(group => group.Count() != 1))
                throw new FormatException("Duplicate original delegate reward branch.");
            rewards = rewardRows.GroupBy(row => (int)row["Id"]).ToDictionary(group => group.Key,
                group => group.OrderBy(row => (int)row["Order"] == -1).ThenBy(row => (int)row["Order"]).ToArray());
            levelNumbers = ((JArray)data["levelNumbers"]).Cast<JObject>().ToDictionary(row => (int)row["Id"]);
            settings = (JObject)data["taskSettings"];
            weights = ((JObject)settings["DelegateTaskRefreshWeights"]).Properties()
                .Select(row => new KeyValuePair<int, int>(int.Parse(row.Name, System.Globalization.CultureInfo.InvariantCulture), (int)row.Value)).ToArray();
            if (weights.Any(row => row.Value < 0) || InitialCompleteCount < 0 || RefreshCount < 0 || MaximumCount < 0)
                throw new FormatException("Invalid original delegate refresh settings.");
        }

        public static OfflineHomeDelegateTaskData Load(string json)
            => new OfflineHomeDelegateTaskData(JObject.Parse(json ?? throw new ArgumentNullException(nameof(json))));
        public TaskConfig Task(int classId) => tasks[classId];
        public JObject CopyCondition(int classId) => (JObject)conditions[classId]["Condition"].DeepClone();
        public IReadOnlyList<JObject> CopyRewardBranches(int id)
            => Array.AsReadOnly(rewards[id].Select(row => (JObject)row.DeepClone()).ToArray());
        public JObject CopyLevelNumber(int id) => (JObject)levelNumbers[id].DeepClone();
        public JObject CopySettings() => (JObject)settings.DeepClone();
        public string Text(string key) => texts[key];

        // Confirmed local policy: filter each group by real acquisition
        // conditions, choose the group by its original weight, then choose an
        // eligible member uniformly. Important delegates consume normal slots.
        public TaskConfig Draw(Func<JObject, bool> acquisitionMet, Func<long, long> nextExclusive)
        {
            if (acquisitionMet == null) throw new ArgumentNullException(nameof(acquisitionMet));
            if (nextExclusive == null) throw new ArgumentNullException(nameof(nextExclusive));
            var groups = new List<(TaskConfig[] rows, int weight)>();
            long total = 0;
            foreach (var weight in weights) {
                if (weight.Value == 0) continue;
                var eligible = Tasks.Where(row => row.GroupId == weight.Key && acquisitionMet(row.Acquisition())).ToArray();
                if (eligible.Length == 0) continue;
                total = checked(total + weight.Value);
                groups.Add((eligible, weight.Value));
            }
            if (total == 0) return null;
            long draw = DrawBounded(nextExclusive, total);
            foreach (var group in groups) {
                if (draw < group.weight) return group.rows[DrawBounded(nextExclusive, group.rows.Length)];
                draw -= group.weight;
            }
            throw new InvalidOperationException("Delegate group draw did not resolve.");
        }

        static long DrawBounded(Func<long, long> draw, long bound)
        {
            long value = draw(bound);
            if (value < 0 || value >= bound) throw new ArgumentOutOfRangeException(nameof(draw), "Random draw exceeds its exclusive bound.");
            return value;
        }
    }
}
