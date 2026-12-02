using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;

public static class DelegateStatusCheck
{
    static int checks;
    static void Require(bool value, string message)
    { if (!value) throw new Exception(message); checks++; }
    static void Throws<T>(Action action) where T : Exception
    { try { action(); } catch (T) { checks++; return; } throw new Exception("Expected " + typeof(T).Name); }

    public static int Run(OfflineHomeDelegateTaskData data)
    {
        var instance = new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 7, TaskClassId = 19000 };
        long owned = 0; bool quota = true; int remaining = 4, reads = 0;
        Func<OfflineHomeDelegateTaskRefresh.Instance, OfflineHomeDelegateTaskStatus> bind = task =>
            new OfflineHomeDelegateTaskStatus(data, task, id => { reads++; return id == 43058 ? owned : 0; },
                () => quota, () => remaining);
        var handIn = bind(instance);
        Require(handIn.IsHandIn && handIn.RequiredItems[43058] == 1 && handIn.MainMonster == -1,
            "Original hand-in target and required quantity");
        Require(handIn.Progress() == (0L, 1L) && !handIn.CanHandIn() && !handIn.CanSubmit() && !handIn.CanFinish(),
            "A new hand-in has no recorded submission and insufficient inventory");
        Require(instance.AdditionParams.Count == 0, "Status queries never initialize or save MultiSubmitTaskParam");
        owned = 1;
        Require(handIn.CanHandIn() && handIn.CanSubmit() && handIn.NeedRedDot() && handIn.Progress() == (0L, 1L),
            "Sufficient inventory permits hand-in without becoming recorded task completion");
        Require(!handIn.HasReward() && !handIn.CanGetReward(), "Configured rule IDs do not fabricate a received server reward snapshot");
        quota = false; reads = 0;
        Require(handIn.CanHandIn() && !handIn.CanSubmit() && !handIn.CanFinish(),
            "Original hand-in readiness is separate from the daily submission gate");
        reads = 0;
        Require(!handIn.CanSubmit() && reads == 0, "An exhausted quota short circuits before reading inventory");
        quota = true; remaining = 0;
        Require(handIn.CanSubmit() && !handIn.NeedRedDot(), "An extra-count item can enable submission while the original daily red dot stays off");
        remaining = 4;
        instance.TaskState = OfflineDelegateTaskState.Completed;
        Require(!handIn.CanSubmit() && handIn.CanFinish() && !handIn.CanGetReward(),
            "A completed state uses the reward action rather than another hand-in");
        instance.AdditionParams["RandomRewardTaskParam"] = "{\"Reward\":{\"1\":1500},\"RewardWithProbability\":null}";
        Require(handIn.HasReward() && handIn.CanGetReward() && handIn.NeedRedDot(), "A saved original reward parameter enables reward presentation");
        Require(handIn.RewardCounts(false)[1] == 1500 && handIn.RewardCounts(true)[1] == 1500,
            "Native reward counts read the actual saved random reward instead of current-level preview rules");
        string rewardCheckpoint = JsonConvert.SerializeObject(instance);
        var displayed = handIn.RewardCounts(false);
        instance.AdditionParams["RandomRewardTaskParam"] = "{\"Reward\":{\"1\":9007199254740993,\"18\":150},\"RewardWithProbability\":{\"1\":7,\"8200\":4}}";
        var total = handIn.RewardCounts(true);
        Require(total[1] == 9007199254741000L && total[18] == 150 && total[8200] == 4,
            "Actual saved ordinary and probability rewards merge duplicate IDs with exact 64-bit counts");
        var visible = handIn.RewardCounts(false);
        Require(visible[1] == 9007199254740993L && visible[18] == 150 && !visible.ContainsKey(8200)
            && displayed[1] == 1500,
            "Original icon filtering excludes saved probability rewards and previous read snapshots stay independent");
        Throws<NotSupportedException>(() => ((IDictionary<int,long>)visible).Add(2, 1));
        var restoredReward = JsonConvert.DeserializeObject<OfflineHomeDelegateTaskRefresh.Instance>(JsonConvert.SerializeObject(instance));
        Require(bind(restoredReward).RewardCounts(true).OrderBy(pair => pair.Key).SequenceEqual(total.OrderBy(pair => pair.Key)),
            "Actual delegate JSON restores all merged reward counts without rolling or scaling them");
        string beforeRewardRead = JsonConvert.SerializeObject(instance);
        handIn.RewardCounts(false); handIn.RewardCounts(true);
        Require(JsonConvert.SerializeObject(instance) == beforeRewardRead,
            "Reward display and total reads leave the persisted instance parameters untouched");
        instance.AdditionParams["RandomRewardTaskParam"] = null;
        Require(handIn.RewardCounts(false).Count == 0 && handIn.RewardCounts(true).Count == 0,
            "Absent saved rewards do not fall back to a rule preview");
        instance.AdditionParams = JsonConvert.DeserializeObject<OfflineHomeDelegateTaskRefresh.Instance>(rewardCheckpoint).AdditionParams;
        quota = false;
        Require(!handIn.CanGetReward() && !handIn.CanFinish() && !handIn.NeedRedDot(), "Completion alone cannot bypass the submission quota");
        quota = true;
        instance.TaskState = OfflineDelegateTaskState.Received;
        Require(!handIn.NeedRedDot(), "A received instance never shows the original red dot");
        instance.TaskState = OfflineDelegateTaskState.Processing;
        instance.AdditionParams["MultiSubmitTaskParam"] = "{\"Times\":1}";
        Require(handIn.RemainingSubmissions() == 0 && !handIn.CanHandIn() && !handIn.CanSubmit(), "A saved submission exhausts the original one-time instance");
        instance.AdditionParams.Remove("MultiSubmitTaskParam");
        instance.AdditionParams["Int64"] = "1";
        Require(handIn.Progress() == (1L, 1L) && !handIn.IsCompleted,
            "The saved scalar and authoritative task state remain distinct");
        var monster = new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 8, TaskClassId = 20003 };
        var kill = bind(monster);
        Require(!kill.IsHandIn && kill.RequiredItems == null && kill.MainMonster == 3201
            && kill.Progress() == (0L, 3L) && !kill.CanHandIn() && !kill.CanSubmit(), "Original monster task target and initial per-instance counter");
        const long exact = 9007199254740993L;
        OfflineTaskParameters.Write(monster.AdditionParams, "Int64", exact);
        Require(kill.Progress() == (exact, 3L) && handIn.Progress() == (1L, 1L), "Independent task instances preserve exact 64-bit counters");
        monster.TaskState = OfflineDelegateTaskState.Completed;
        Require(kill.CanFinish(), "A completed monster task uses the original completion gate");
        var clone = JsonConvert.DeserializeObject<OfflineHomeDelegateTaskRefresh.Instance>(JsonConvert.SerializeObject(monster));
        Require(bind(clone).Progress() == (exact, 3L), "The actual task JSON representation restores the scalar counter exactly");
        monster.AdditionParams["Int64"] = "2 3";
        Throws<JsonReaderException>(() => kill.Progress());
        monster.AdditionParams["Int64"] = "\"invalid\"";
        Throws<JsonSerializationException>(() => kill.Progress());
        monster.AdditionParams["Int64"] = "";
        Require(OfflineTaskParameters.TryRead<long>(monster.AdditionParams, "Int64", out long blank) && blank == 0,
            "An existing empty original parameter retains presence with its default value");
        Require(!OfflineTaskParameters.TryRead<long>(monster.AdditionParams, "Missing", out blank) && blank == 0,
            "A missing original parameter stays absent");
        Throws<ArgumentException>(() => OfflineTaskParameters.TryRead<long>(monster.AdditionParams, "", out blank));
        var high = bind(new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 9, TaskClassId = 19005 });
        instance.TaskState = OfflineDelegateTaskState.Completed;
        Require(OfflineHomeDelegateTaskStatus.Compare(high, handIn) < 0,
            "Original important-group order precedes completed status in the delegate list");
        high = bind(new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 10, TaskClassId = 19000 });
        Require(OfflineHomeDelegateTaskStatus.Compare(handIn, high) < 0,
            "Within a group, completed instances precede processing instances");
        instance.TaskState = OfflineDelegateTaskState.Processing;
        Require(OfflineHomeDelegateTaskStatus.Compare(handIn, high) == 0,
            "Original equal rows do not invent a task-instance ID tiebreaker");
        high = bind(new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 11, TaskClassId = 19005,
            TaskState = OfflineDelegateTaskState.Received });
        Require(OfflineHomeDelegateTaskStatus.Compare(handIn, high) < 0,
            "Received state precedes important-group comparison");
        Require(data.Tasks.All(task => bind(new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 1,
            TaskClassId = task.ClassId }).Progress().current == 0), "Every selected delegate uses the migrated two-type scalar progress contract");
        return checks;
    }
}
