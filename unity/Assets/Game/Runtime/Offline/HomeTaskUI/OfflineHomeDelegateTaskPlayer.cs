using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeTaskUI;
using TaskIcon = Zjcs.Official.HomeTaskUI.ItemIcon;

namespace Zjcs.Offline.HomeTaskUI
{
    public interface IOfflineHomeDelegateTaskOperations
    {
        bool CanNavigate(long instanceId, int classId);
        void Navigate(long instanceId, int classId, IMapInputSupportHandlerProxy input, INavigateManager navigation, object context);
        ITaskTraceTarget TraceTarget(long instanceId, int classId);
        void Submit(long instanceId, long count);
        void ShowError(int code);
        void PopulateRewardIcons(long instanceId, int classId, IItemIconManager icons, Transform slot, List<TaskIcon> result);
    }

    // A native UI projection of the one committed ledger. Positive saved instance
    // IDs are encoded as negative UI IDs so they cannot alias mainline class IDs.
    // The profile, random stream and transaction owner retain their original IDs.
    public sealed class OfflineHomeDelegateTaskPlayer : IHomeTaskPlayer, IHomeDelegateTaskListServices, IDisposable
    {
        readonly OfflineMainlineProgressSession profile;
        readonly OfflineHomeDelegateTaskSession session;
        readonly OfflineHomeDelegateTaskData data;
        readonly OfflineHomeDelegateTaskDescriptions descriptions;
        readonly IOfflineHomeDelegateTaskOperations operations;
        readonly Func<DateTime> now;
        readonly Func<long> combatRating;
        readonly Func<SubRank> subRank;
        readonly HashSet<int> highValueGroups;
        readonly Dictionary<long, Task> models = new Dictionary<long, Task>();
        Dictionary<long, string> signatures = new Dictionary<long, string>();
        OfflineHomeDelegateTaskRefresh.State ledger;
        bool disposed;
        readonly HomeTaskPlayerEvent<PlayerTaskDataWrap> added, updated;
        readonly HomeTaskPlayerEvent<long> removed, debugTime;
        readonly HomeTaskPlayerEvent<PlayerItemDataWrap, long, AwardSourceData> items;
        readonly HomeTaskPlayerEvent<long,long> combat;
        readonly HomeTaskPlayerEvent<SubRank> rank;
        readonly HomeTaskPlayerEvent<int,int,MapRegionStatus,MapRegionStatus> maps;
        readonly HomeTaskPlayerEvent<int> levels;

        public OfflineHomeDelegateTaskPlayer(OfflineMainlineProgressSession profile, OfflineHomeDelegateTaskSession session,
            OfflineHomeDelegateTaskData data, IOfflineHomeDelegateTaskOperations operations, Func<DateTime> now,
            Func<long> combatRating, Func<SubRank> subRank, Action<Exception> reportException)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.session = session ?? throw new ArgumentNullException(nameof(session));
            this.data = data ?? throw new ArgumentNullException(nameof(data));
            descriptions = new OfflineHomeDelegateTaskDescriptions(data, GetItemAmount);
            this.operations = operations ?? throw new ArgumentNullException(nameof(operations));
            this.now = now ?? throw new ArgumentNullException(nameof(now));
            this.combatRating = combatRating ?? throw new ArgumentNullException(nameof(combatRating));
            this.subRank = subRank ?? throw new ArgumentNullException(nameof(subRank));
            if (reportException == null) throw new ArgumentNullException(nameof(reportException));
            highValueGroups = new HashSet<int>(data.CopySettings()["DelegateTaskHighValueGroupIds"].Values<int>());
            added = new HomeTaskPlayerEvent<PlayerTaskDataWrap>(reportException); updated = new HomeTaskPlayerEvent<PlayerTaskDataWrap>(reportException);
            removed = new HomeTaskPlayerEvent<long>(reportException); debugTime = new HomeTaskPlayerEvent<long>(reportException);
            items = new HomeTaskPlayerEvent<PlayerItemDataWrap,long,AwardSourceData>(reportException);
            combat = new HomeTaskPlayerEvent<long,long>(reportException); rank = new HomeTaskPlayerEvent<SubRank>(reportException);
            maps = new HomeTaskPlayerEvent<int,int,MapRegionStatus,MapRegionStatus>(reportException); levels = new HomeTaskPlayerEvent<int>(reportException);
            Install(session.Read());
            signatures = Snapshot();
        }

        public event Action<PlayerTaskDataWrap> OnTaskAdd { add => added.AddListener(value); remove => added.RemoveListener(value); }
        public event Action<PlayerTaskDataWrap> OnTaskUpdate { add => updated.AddListener(value); remove => updated.RemoveListener(value); }
        public event Action<long> OnTaskRemove { add => removed.AddListener(value); remove => removed.RemoveListener(value); }
        public event Action<long> OnDebugTimeOffset { add => debugTime.AddListener(value); remove => debugTime.RemoveListener(value); }
        public event Action<PlayerItemDataWrap,long,AwardSourceData> OnItemCountUpdate { add => items.AddListener(value); remove => items.RemoveListener(value); }
        public event Action<long,long> OnCombatRatingChanged { add => combat.AddListener(value); remove => combat.RemoveListener(value); }
        public event Action<SubRank> OnSubRankUpdate { add => rank.AddListener(value); remove => rank.RemoveListener(value); }
        public event Action<int,int,MapRegionStatus,MapRegionStatus> OnMapStatusUpdate { add => maps.AddListener(value); remove => maps.RemoveListener(value); }
        public event Action<int> OnLevelUpdate { add => levels.AddListener(value); remove => levels.RemoveListener(value); }
        public IHomeTaskPlayer Player => this;
        public IEnumerable<PlayerTask> Tasks { get { EnsureAlive(); return ledger.Tasks.Select(value => (PlayerTask)models[value.TaskId]).ToArray(); } }
        public bool Gm => false;
        public int Level { get { EnsureAlive(); return profile.Save.Player.Level; } }
        public long CombatRating { get { EnsureAlive(); return combatRating(); } }
        public SubRank SubRank { get { EnsureAlive(); return subRank(); } }
        public long GetItemAmount(int id) { EnsureAlive(); return profile.InventoryCount(id); }
        public bool HasItems(Dictionary<int,long> required) { EnsureAlive(); return required == null || required.All(value => GetItemAmount(value.Key) >= value.Value); }
        public IEnumerable<PlayerTask> PinTasks() { EnsureAlive(); return Tasks.Where(value => value.DataWrap.Pinned).ToArray(); }
        public bool IsPinnedTask(long id) => GetTaskData(id)?.DataWrap.Pinned ?? false;
        public PlayerTask GetTaskData(long uiId)
        { EnsureAlive(); return uiId < 0 && uiId != long.MinValue && models.TryGetValue(-uiId, out var task) ? task : null; }
        public static long UiId(long instanceId)
        { if (instanceId <= 0) throw new ArgumentOutOfRangeException(nameof(instanceId)); return -instanceId; }
        public long InstanceId(PlayerTask task) => RequireTask(task).Instance.TaskId;
        public TaskType TaskTypeOf(PlayerTask task) { RequireTask(task); return TaskType.Delegate; }
        public bool IsReceived(PlayerTask task) => Status(task).IsReceived;
        public int CompareTasks(PlayerTask left, PlayerTask right) => CompareDelegateTasks(left, right);
        public int CompareDelegateTasks(PlayerTask left, PlayerTask right) => OfflineHomeDelegateTaskStatus.Compare(Status(left), Status(right));
        public IHomeTaskRowInfo RowInfo(PlayerTask task) => RequireTask(task).Row;
        public string Description(PlayerTask task) { RequireTask(task); return descriptions.Description(task.TaskClassId); }
        public IReadOnlyDictionary<int, long> RewardCounts(PlayerTask task, bool includeProbabilityRewards)
            => Status(task).RewardCounts(includeProbabilityRewards);
        public OfflineHomeDelegateTaskStatus Status(PlayerTask task)
        { var value = RequireTask(task); return new OfflineHomeDelegateTaskStatus(data, value.Instance, GetItemAmount, CanFinishMore, () => RemainingCount); }
        public int RemainingCount { get { EnsureAlive(); return OfflineHomeDelegateTaskDailyRecord.Remaining(ledger.Daily, now(), data.InitialCompleteCount, SameDay); } }
        public bool CanFinishMore() { EnsureAlive(); return OfflineHomeDelegateTaskDailyRecord.CanFinishMore(ledger.Daily, now(), data.InitialCompleteCount, GetItemAmount(data.AddCountItemId) > 0, SameDay); }
        public bool CanContinueMore() { EnsureAlive(); return OfflineHomeDelegateTaskDailyRecord.CanContinueMore(ledger.Daily, now(), data.InitialCompleteCount,
            GetItemAmount(data.AddCountItemId) > 0, ledger.Tasks.Count, data.MaximumCount, SameDay); }
        static bool SameDay(DateTime left, DateTime right) => left != default && OfflineRefreshClock.DayStart(left) == OfflineRefreshClock.DayStart(right);

        // The owner invokes this after a real profile commit. Install all new
        // identities and state before publishing any native add/remove callback.
        public void RefreshTasks()
        {
            EnsureAlive(); var previous = signatures;
            Install(session.Read()); var current = Snapshot(); signatures = current;
            foreach (long id in previous.Keys.Where(id => !current.ContainsKey(id))) removed.Invoke(UiId(id));
            foreach (long id in ledger.Tasks.Select(value => value.TaskId)) {
                if (!previous.TryGetValue(id, out var before)) added.Invoke(models[id]);
                else if (before != current[id]) updated.Invoke(models[id]);
            }
        }
        void Install(OfflineHomeDelegateTaskRefresh.State state)
        {
            foreach (var instance in state.Tasks) {
                if (models.TryGetValue(instance.TaskId, out var old) && old.TaskClassId != instance.TaskClassId)
                    throw new InvalidDataException("A committed delegate instance changed its original definition.");
            }
            foreach (long id in models.Keys.Where(id => state.Tasks.All(value => value.TaskId != id)).ToArray()) models.Remove(id);
            foreach (var instance in state.Tasks) {
                if (!models.TryGetValue(instance.TaskId, out var task)) models.Add(instance.TaskId, task = new Task(this, data.Task(instance.TaskClassId)));
                task.Instance = instance;
            }
            ledger = state;
        }
        Dictionary<long,string> Snapshot() => ledger.Tasks.ToDictionary(value => value.TaskId, value => {
            var status = Status(models[value.TaskId]);
            return string.Join("|", (int)value.TaskState, value.Pinned, value.CreateTime.Ticks,
                new JObject(value.AdditionParams.OrderBy(pair => pair.Key, StringComparer.Ordinal).Select(pair => new JProperty(pair.Key, pair.Value))).ToString(Newtonsoft.Json.Formatting.None),
                status.CanHandIn(), status.CanFinish(), status.CanGetReward());
        });
        Task RequireTask(PlayerTask value)
        {
            EnsureAlive();
            if (!(value is Task task) || !ReferenceEquals(task.Owner, this) || !models.TryGetValue(task.Instance.TaskId, out var active) || !ReferenceEquals(active, task))
                throw new ArgumentException("A current delegate instance owned by this player is required.", nameof(value));
            return task;
        }
        public void NotifyItemCountUpdate(int id, long previous, AwardSourceData source = null)
        { EnsureAlive(); items.Invoke(new Item(id), previous, source); }
        public void NotifyCombatRatingChanged(long previous, long current) { EnsureAlive(); combat.Invoke(previous, current); }
        public void NotifySubRankUpdate(SubRank value) { EnsureAlive(); rank.Invoke(value); }
        public void NotifyMapStatusUpdate(int map, int region, MapRegionStatus before, MapRegionStatus after) { EnsureAlive(); maps.Invoke(map, region, before, after); }
        public void NotifyLevelUpdate(int value) { EnsureAlive(); levels.Invoke(value); }
        sealed class Item : PlayerItemDataWrap
        { readonly ItemInfo info; public Item(int id) { info = new ItemInfo { ClassId = id }; } public override ItemInfo Info => info; }

        sealed class Row : TaskInfo, IHomeTaskRowInfo
        {
            readonly Task task;
            readonly JObject source;
            readonly ICondition finish;
            public Row(Task task, OfflineHomeDelegateTaskData.TaskConfig definition)
            {
                this.task = task; source = definition.CopyOriginalRow();
                if (source["DisplayCondition"].Type != JTokenType.Null || (int)source["Duration"] != 0
                    || !(bool)source["AcceptMultiple"] || !(bool)source["RepeatAccept"] || (int)source["ClaimType"] != 1)
                    throw new NotSupportedException("Review expanded native delegate instance rules.");
                finish = new Finish(task);
                foreach (var value in ((JObject)source["NpcFriendshipReward"]).Properties()) {
                    int id = int.Parse(value.Name, System.Globalization.CultureInfo.InvariantCulture);
                    if (id > 0) PublishNpcId = id;
                }
            }
            public int ClassId => task.TaskClassId;
            public TaskType TaskType => TaskType.Delegate;
            public override ICondition DisplayCondition => null;
            public override ICondition FinishCondition => finish;
            public override bool IsAllowTrace => !(bool)source["BanTrace"];
            public override bool AutoTracing => (bool)source["AutoTracing"];
            public override bool ShowProgressBar => (bool)source["ShowProgressBar"];
            public override int Order => (int)source["Order"];
            public override ITaskTraceTarget GetTaskTraceTarget() => task.Owner.operations.TraceTarget(task.Instance.TaskId, ClassId);
            public bool IsUnlimit => (bool)source["IsUnlimit"];
            public long CompletedTimes => (long)source["CompletedTimes"];
            public bool IsHighValueTask => task.Owner.highValueGroups.Contains((int)source["GroupId"]);
            public int PublishNpcId { get; }
        }
        sealed class Finish : ICondition
        {
            readonly Task task;
            public Finish(Task task) { this.task = task; }
            public override ConditionType Type => ConditionType.Other;
            public override (long,long) GetProgress(DataHub data) => task.Owner.Status(task).Progress();
            public override bool IsMet(DataHub data) { var (current, target) = GetProgress(data); return current >= target; }
            public override bool IsMet(IHomeTaskPlayer player) { task.RequirePlayer(player); return IsMet((DataHub)null); }
            public override ConditionDescComponent GetDescComponent(DataHub data, object context, string met, string notMet)
                => task.Owner.descriptions.Progress(task.TaskClassId, task.Owner.Status(task).Progress().current, met, notMet);
        }
        sealed class Task : PlayerTaskDataWrap
        {
            public readonly OfflineHomeDelegateTaskPlayer Owner;
            public readonly Row Row;
            readonly int classId;
            public OfflineHomeDelegateTaskRefresh.Instance Instance;
            public Task(OfflineHomeDelegateTaskPlayer owner, OfflineHomeDelegateTaskData.TaskConfig definition)
            { Owner = owner; classId = definition.ClassId; Row = new Row(this, definition); }
            public void RequirePlayer(IHomeTaskPlayer player)
            { if (!ReferenceEquals(player, Owner)) throw new ArgumentException("Require the owning delegate player.", nameof(player)); Owner.RequireTask(this); }
            public override long TaskId => UiId(Instance.TaskId);
            public override int TaskClassId => classId;
            public override PlayerTaskDataWrap DataWrap => this;
            public override bool Pinned => Instance.Pinned;
            public override TaskInfo Info() => Row;
            public override bool IsCompletedState() => Owner.Status(this).IsCompleted;
            public override bool IsHandInItemsTask() => Owner.Status(this).IsHandIn;
            public override Dictionary<int,long> GetNeedHandInItemsDict() => Owner.Status(this).RequiredItems?.ToDictionary(value => value.Key, value => value.Value);
            public override bool CanGetReward(IHomeTaskPlayer player) { RequirePlayer(player); return Owner.Status(this).CanGetReward(); }
            public override bool CanFinish(IHomeTaskPlayer player) { RequirePlayer(player); return Owner.Status(this).CanFinish(); }
            public override void InitRewardIconWithProbability(IItemIconManager icons, Transform slot, List<TaskIcon> result)
            { Owner.RequireTask(this); Owner.operations.PopulateRewardIcons(Instance.TaskId, classId, icons, slot, result); }
            public override bool CanNavigate() { Owner.RequireTask(this); return Owner.operations.CanNavigate(Instance.TaskId, classId); }
            public override void Navigate(IMapInputSupportHandlerProxy input, INavigateManager navigation, object context)
            { Owner.RequireTask(this); Owner.operations.Navigate(Instance.TaskId, classId, input, navigation, context); }
            public override void Submit(IHomeTaskPlayer player, long count)
            { RequirePlayer(player); if (!CanFinish(player)) { Owner.operations.ShowError(1202); return; } Owner.operations.Submit(Instance.TaskId, count); }
            public override bool ShouldShowCountdown() => false;
            public override TimeSpan? GetRemainTime() => null;
        }
        void EnsureAlive() { if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeDelegateTaskPlayer)); }
        public void Dispose()
        {
            if (disposed) return; disposed = true; models.Clear(); signatures.Clear();
            added.ClearListener(); updated.ClearListener(); removed.ClearListener(); debugTime.ClearListener();
            items.ClearListener(); combat.ClearListener(); rank.ClearListener(); maps.ClearListener(); levels.ClearListener();
        }
    }
}
