using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Globalization;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Original task row queries over a particular instance. Reading never
    // initializes counters or changes inventory, task state or a save receipt.
    public sealed class OfflineHomeDelegateTaskStatus
    {
        sealed class MultiSubmitTaskParam { public long Times = 0; }
        sealed class RandomRewardTaskParam {
            public Dictionary<int, long> Reward = null, RewardWithProbability = null;
        }
        readonly JObject row, finish;
        readonly OfflineHomeDelegateTaskRefresh.Instance instance;
        readonly Func<int, long> itemCount;
        readonly Func<bool> canFinishMore;
        readonly Func<int> remainingDaily;
        readonly int groupPriority;
        readonly IReadOnlyDictionary<int, long> needed;
        public long TaskId => instance.TaskId;
        public int ClassId => instance.TaskClassId;
        public bool IsHandIn => (string)finish["_type"] == "HandInItemCondition";
        public bool IsCompleted => instance.TaskState == OfflineDelegateTaskState.Completed;
        public bool IsReceived => instance.TaskState == OfflineDelegateTaskState.Received;
        public IReadOnlyDictionary<int, long> RequiredItems => needed;
        public int MainMonster => IsHandIn ? -1 : ((JArray)finish["MonsterIds"]).Values<int>().DefaultIfEmpty(-1).First();

        public OfflineHomeDelegateTaskStatus(OfflineHomeDelegateTaskData data,
            OfflineHomeDelegateTaskRefresh.Instance instance, Func<int, long> itemCount,
            Func<bool> canFinishMore, Func<int> remainingDaily)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            this.instance = instance ?? throw new ArgumentNullException(nameof(instance));
            this.itemCount = itemCount ?? throw new ArgumentNullException(nameof(itemCount));
            this.canFinishMore = canFinishMore ?? throw new ArgumentNullException(nameof(canFinishMore));
            this.remainingDaily = remainingDaily ?? throw new ArgumentNullException(nameof(remainingDaily));
            row = data.Task(instance.TaskClassId).CopyOriginalRow();
            finish = (JObject)row["FinishCondition"];
            if ((bool)row["IsSeries"] || (bool)row["IsUnlimit"] || (long)row["CompletedTimes"] != 1
                || (int)row["PreviewConditionId"] != -1 || (bool)row["UseConditionLimit"]
                || (string)finish["_type"] != "HandInItemCondition" && (string)finish["_type"] != "GameMonsterDestroyCondition")
                throw new NotSupportedException("Review newly expanded delegate status rules.");
            needed = IsHandIn ? new ReadOnlyDictionary<int, long>(((JObject)finish["Items"]).Properties()
                .ToDictionary(item => int.Parse(item.Name, CultureInfo.InvariantCulture), item => (long)item.Value)) : null;
            int index = data.CopySettings()["DelegateTaskHighValueGroupIds"].Values<int>().ToList().IndexOf((int)row["GroupId"]);
            groupPriority = index >= 0 ? index : int.MaxValue;
        }

        public (long current, long target) Progress()
        {
            OfflineTaskParameters.TryRead<long>(instance.AdditionParams, "Int64", out long current);
            return (current, IsHandIn ? 1 : (long)finish["Count"]);
        }

        public long RemainingSubmissions()
        {
            OfflineTaskParameters.TryRead<MultiSubmitTaskParam>(instance.AdditionParams, "MultiSubmitTaskParam", out var value);
            return (long)row["CompletedTimes"] - (value?.Times ?? 0);
        }

        public bool CanHandIn()
        {
            if (RemainingSubmissions() <= 0) return false;
            if (needed == null) return false;
            foreach (var item in needed) if (itemCount(item.Key) < item.Value) return false;
            return true;
        }

        public bool CanSubmit()
        {
            if (IsCompleted || !canFinishMore() || RemainingSubmissions() <= 0) return false;
            return IsHandIn && CanHandIn();
        }

        public bool CanFinish() => IsCompleted && canFinishMore();

        public bool HasReward()
        {
            if (((JObject)row["Reward"]).Count > 0) return true;
            OfflineTaskParameters.TryRead<RandomRewardTaskParam>(instance.AdditionParams, "RandomRewardTaskParam", out var value);
            return (value?.Reward?.Count ?? 0) > 0 || (value?.RewardWithProbability?.Count ?? 0) > 0;
        }

        // PlayerTaskDataUtils.GetTotalReward: fixed and persisted random counts
        // add by item ID. TaskDataUtils excludes RandomRewardProbability when
        // drawing ordinary reward icons; those saved counts are still part of
        // the total reward. Neither path evaluates a reward rule or draws RNG.
        public IReadOnlyDictionary<int, long> RewardCounts(bool includeProbabilityRewards)
        {
            var result = ((JObject)row["Reward"]).Properties().ToDictionary(
                item => int.Parse(item.Name, CultureInfo.InvariantCulture), item => (long)item.Value);
            OfflineTaskParameters.TryRead<RandomRewardTaskParam>(instance.AdditionParams, "RandomRewardTaskParam", out var value);
            Merge(value?.Reward);
            if (includeProbabilityRewards) Merge(value?.RewardWithProbability);
            return new ReadOnlyDictionary<int, long>(result);

            void Merge(Dictionary<int, long> rewards)
            {
                if (rewards == null) return;
                foreach (var item in rewards) {
                    result.TryGetValue(item.Key, out long previous);
                    result[item.Key] = unchecked(previous + item.Value);
                }
            }
        }

        public bool CanGetReward() => IsCompleted && HasReward() && canFinishMore();

        public bool NeedRedDot()
        {
            if (IsReceived || remainingDaily() <= 0 || !canFinishMore()) return false;
            return CanGetReward() || IsHandIn && CanHandIn();
        }

        // PlayerTaskComparer.mDelegateTaskPanelPriorityList. All selected
        // preview-limit scores are zero; keep ties equal, without an ID tiebreak.
        public static int Compare(OfflineHomeDelegateTaskStatus left, OfflineHomeDelegateTaskStatus right)
        {
            if (left == null || right == null) throw new ArgumentNullException();
            int value = left.IsReceived.CompareTo(right.IsReceived);
            if (value != 0) return value;
            value = left.groupPriority.CompareTo(right.groupPriority);
            if (value != 0) return value;
            value = right.IsCompleted.CompareTo(left.IsCompleted);
            if (value != 0) return value;
            value = right.CanSubmit().CompareTo(left.CanSubmit());
            if (value != 0) return value;
            value = right.CanHandIn().CompareTo(left.CanHandIn());
            if (value != 0) return value;
            value = ((int)left.row["Order"]).CompareTo((int)right.row["Order"]);
            return value != 0 ? value : left.ClassId.CompareTo(right.ClassId);
        }
    }
}
