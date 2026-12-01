using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using TaskUI = Zjcs.Official.HomeTaskUI;

public static partial class HomeDelegateTaskRuntimeValidation
{
    sealed class NativePlayerOperations : IOfflineHomeDelegateTaskOperations
    {
        public int Navigations, Submits, Error;
        public long Instance;
        public bool CanNavigate(long instance, int classId) => true;
        public void Navigate(long instance, int classId, TaskUI.IMapInputSupportHandlerProxy input, TaskUI.INavigateManager navigation, object context)
        { Navigations++; Instance = instance; }
        public TaskUI.ITaskTraceTarget TraceTarget(long instance, int classId) => null;
        public void Submit(long instance, long count) { if (count != 1) throw new InvalidOperationException(); Submits++; Instance = instance; }
        public void ShowError(int code) { Error = code; }
        public void PopulateRewardIcons(long instance, int classId, TaskUI.IItemIconManager icons, Transform slot, List<TaskUI.ItemIcon> result)
            => throw new NotSupportedException("Actual native reward icons are verified with the bound original prefab.");
        public TaskUI.ConditionDescComponent Describe(long instance, int classId, string met, string notMet)
            => throw new NotSupportedException("Actual condition text is verified with the bound original prefab.");
    }
    static void CheckNativePlayer(OfflineMainlineProgressSession profile, ProfileSlotCatalog slots, OfflineHomeDelegateTaskData data)
    {
        string ledgerBefore = profile.Save.Tasks.DelegateStateJson;
        var inventoryBefore = profile.Save.Player.Inventory;
        var session = new OfflineHomeDelegateTaskSession(profile, data, _ => true, _ => new OfflineHomeDelegateTaskConditionContext {
            Level = () => int.MaxValue, ItemCount = __ => long.MaxValue, NpcFriendshipLevel = __ => int.MaxValue,
            RegionActive = (__, ___) => true, CanGetItem = __ => true, CanFightMonster = __ => true
        });
        var state = session.Read(); DateTime now = state.Daily.LastUpdate;
        string path = slots.GetProgressPath("slot-1"); byte[] saved = File.ReadAllBytes(path);
        var operations = new NativePlayerOperations(); var errors = new List<Exception>();
        var player = new OfflineHomeDelegateTaskPlayer(profile, session, data, operations, () => now, () => 1234, () => (TaskUI.SubRank)3, errors.Add);
        try {
            var original = player.Tasks.ToArray();
            Require(original.Length == 10 && original.All(task => task.TaskId < 0 && player.InstanceId(task) > 0
                && ReferenceEquals(player.GetTaskData(task.TaskId), task)), "Native tasks restore the actual ten saved instance identities without aliasing mainline IDs");
            Require(player.GetTaskData(1) == null && player.GetTaskData(long.MinValue) == null && player.GetTaskData(0) == null,
                "Positive mainline identifiers and invalid signed identities cannot resolve a delegate instance");
            Require(player.Level == profile.Save.Player.Level && player.CombatRating == 1234 && player.SubRank == (TaskUI.SubRank)3
                && player.RemainingCount == data.InitialCompleteCount, "The native delegate player reads actual profile attributes and shared daily quota");
            foreach (var task in original) {
                var source = data.Task(task.TaskClassId).CopyOriginalRow(); var row = player.RowInfo(task);
                int npcId = ((JObject)source["NpcFriendshipReward"]).Properties().Select(value => int.Parse(value.Name)).Last(value => value > 0);
                Require(row.ClassId == task.TaskClassId && row.PublishNpcId == npcId && row.TaskType == TaskUI.TaskType.Delegate
                    && task.Info().Order == (int)source["Order"] && task.Info().IsAllowTrace == !(bool)source["BanTrace"]
                    && task.Info().AutoTracing == (bool)source["AutoTracing"] && row.CompletedTimes == (long)source["CompletedTimes"],
                    "Native delegate row metadata retains the original task parser fields and publisher derivation");
            }
            Require(File.ReadAllBytes(path).SequenceEqual(saved), "Constructing and querying native tasks creates no reward, instance or profile write");
            int added = 0, removed = 0, updated = 0; bool coherent = true;
            player.OnTaskAdd += task => { added++; coherent &= player.GetTaskData(task.TaskId) == task && player.Tasks.Any(); };
            player.OnTaskRemove += id => { removed++; coherent &= player.GetTaskData(id) == null; };
            player.OnTaskUpdate += task => { updated++; coherent &= player.GetTaskData(task.TaskId) == task; };
            int handInId = data.Tasks.First(value => (string)value.CopyOriginalRow()["FinishCondition"]["_type"] == "HandInItemCondition").ClassId;
            int monsterId = data.Tasks.First(value => (string)value.CopyOriginalRow()["FinishCondition"]["_type"] == "GameMonsterDestroyCondition").ClassId;
            var required = ((JObject)data.Task(handInId).CopyOriginalRow()["FinishCondition"]["Items"]).Properties().ToDictionary(value => int.Parse(value.Name), value => (long)value.Value);
            var detached = session.Read(); detached.Tasks.Clear();
            for (int i = 0; i < 3; i++) detached.Tasks.Add(new OfflineHomeDelegateTaskRefresh.Instance {
                TaskId = detached.NextTaskId++, TaskClassId = i < 2 ? handInId : monsterId,
                TaskState = OfflineDelegateTaskState.Processing, CreateTime = now
            });
            Require(profile.ApplyInventoryTransaction("delegate-native-player:seed:" + Guid.NewGuid().ToString("N"), next => {
                next.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(detached, data);
                foreach (var item in required) {
                    var stack = next.Player.Inventory.FirstOrDefault(value => value.ItemId == item.Key);
                    if (stack != null) stack.Count = 0;
                }
            }).IsApplied, "The native-instance probe uses an actual isolated shared-profile commit");
            player.RefreshTasks(); var tasks = player.Tasks.ToArray();
            Require(tasks.Length == 3 && added == 3 && removed == 10 && updated == 0 && coherent,
                "A committed replacement installs all native identities before emitting the original remove/add events");
            var first = tasks[0]; var second = tasks[1]; var monster = tasks[2];
            Require(first.TaskClassId == second.TaskClassId && first.TaskId != second.TaskId && !ReferenceEquals(first, second),
                "Two saved instances of the same delegate definition remain separate native rows");
            Require(first.IsHandInItemsTask() && first.GetNeedHandInItemsDict().Count == required.Count && !player.Status(first).CanHandIn()
                && player.Status(first).Progress() == (0L, 1L), "A material task reads its original targets and saved delivery scalar independently of inventory");
            var itemsCopy = first.GetNeedHandInItemsDict(); itemsCopy.Clear();
            Require(first.GetNeedHandInItemsDict().Count == required.Count, "Native target dictionaries cannot mutate the immutable task definition");
            Require(!monster.IsHandInItemsTask() && monster.GetNeedHandInItemsDict() == null && player.Status(monster).MainMonster > 0,
                "Native monster tasks keep their distinct target kind and actual primary monster");
            int itemEvents = 0; player.OnItemCountUpdate += (item, previous, source) => itemEvents++;
            Require(profile.ApplyInventoryTransaction("delegate-native-player:inventory:" + Guid.NewGuid().ToString("N"), next => {
                foreach (var item in required) {
                    var stack = next.Player.Inventory.FirstOrDefault(value => value.ItemId == item.Key);
                    if (stack == null) next.Player.Inventory.Add(stack = new OfflineItemStack { ItemId = item.Key });
                    stack.Count = item.Value;
                }
            }).IsApplied, "A real inventory commit supplies the native material readiness owner");
            player.RefreshTasks();
            Require(updated == 2 && ReferenceEquals(first, player.GetTaskData(first.TaskId)) && player.Status(first).CanHandIn()
                && !first.Info().FinishCondition.IsMet(player) && player.Status(first).Progress() == (0L, 1L),
                "Inventory readiness refreshes both native instances while preserving their identities and unsubmitted progress");
            player.NotifyItemCountUpdate(required.Keys.First(), 0);
            Require(itemEvents == 1, "Committed inventory notifications use the native player's actual item event channel");
            first.Submit(player, 1);
            Require(operations.Submits == 0 && operations.Error == 1202, "The original native submit guard rejects an uncompleted material task");
            var delivered = session.Read(); var record = delivered.Tasks.Single(value => OfflineHomeDelegateTaskPlayer.UiId(value.TaskId) == first.TaskId);
            record.TaskState = OfflineDelegateTaskState.Completed; OfflineTaskParameters.Write(record.AdditionParams, "Int64", 1L);
            record.AdditionParams["RandomRewardTaskParam"] = "{\"Reward\":{\"1\":5},\"RewardWithProbability\":{}}";
            Require(profile.ApplyInventoryTransaction("delegate-native-player:completed-fixture:" + Guid.NewGuid().ToString("N"),
                next => next.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(delivered, data)).IsApplied,
                "The completed-state fixture is isolated and explicitly committed before native observation");
            player.RefreshTasks(); saved = File.ReadAllBytes(path);
            Require(first.IsCompletedState() && first.CanGetReward(player) && first.CanFinish(player) && first.Info().FinishCondition.IsMet(player)
                && !second.IsCompletedState() && player.Status(second).Progress() == (0L, 1L),
                "Native completed/reward state follows only the matching saved instance and its persisted parameters");
            first.Submit(player, 1); first.Navigate(null, null, null);
            Require(operations.Submits == 1 && operations.Navigations == 1 && operations.Instance == player.InstanceId(first)
                && File.ReadAllBytes(path).SequenceEqual(saved),
                "Native submit/navigation dispatch decode the original saved instance identity without granting test rewards");
            var ordered = tasks.ToList(); ordered.Sort(player.CompareDelegateTasks);
            Require(player.IsReceived(first) == false && ordered.Contains(first) && errors.Count == 0,
                "The actual native list owner uses the shared original delegate status/comparer without callback errors");
            now = now.AddDays(1);
            Require(session.Refresh(now).IsApplied, "The actual daily refresh replaces all three old native fixtures");
            player.RefreshTasks();
            Require(player.Tasks.Count() == 10 && player.GetTaskData(first.TaskId) == null && coherent,
                "A committed daily refresh removes stale native instance identities and installs today's ten delegates");
            bool staleRejected = false; try { player.Status(first); } catch (ArgumentException) { staleRejected = true; }
            Require(staleRejected, "A retained stale row cannot query or submit a different current delegate instance");
        }
        finally {
            player.Dispose();
            Require(profile.ApplyInventoryTransaction("delegate-native-player:restore:" + Guid.NewGuid().ToString("N"), next => {
                next.Tasks.DelegateStateJson = ledgerBefore; next.Player.Inventory = inventoryBefore;
            }).IsApplied, "Restore the isolated native-player fixture after its checks");
        }
        bool disposed = false; try { _ = player.Tasks; } catch (ObjectDisposedException) { disposed = true; }
        Require(disposed, "Disposed native delegate owners reject later view queries");
    }
}
