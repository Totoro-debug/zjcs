using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.WorldUI;
using TaskIcon = Zjcs.Official.HomeTaskUI.ItemIcon;
using Object = UnityEngine.Object;
using TaskCondition = Zjcs.Official.HomeTaskUI.ICondition;

public sealed partial class HomeTaskPanelValidationDriver
{
    sealed class RowCondition : TaskCondition
    {
        public bool Met;
        public override ConditionType Type => ConditionType.Other;
        public override bool IsMet(DataHub data) => Met;
        public override bool IsMet(IHomeTaskPlayer player) => Met;
        public override (long,long) GetProgress(DataHub data) => throw new NotSupportedException();
        public override ConditionDescComponent GetDescComponent(DataHub data, object context, string met, string notMet) => throw new NotSupportedException();
    }
    sealed class RowInfo : TaskInfo, IHomeTaskRowInfo
    {
        public int Id;
        public readonly RowCondition Condition = new RowCondition();
        public bool Unlimited;
        public long Maximum = 1;
        public int ClassId => Id;
        public TaskType TaskType => Type;
        public override TaskCondition FinishCondition => Condition;
        public TaskCondition Display;
        public TaskType Type = TaskType.Normal;
        public override TaskCondition DisplayCondition => Display;
        public override bool IsAllowTrace => false;
        public override bool ShowProgressBar => false;
        public override int Order => 0;
        public override bool AutoTracing => false;
        public override ITaskTraceTarget GetTaskTraceTarget() => null;
        public bool IsUnlimit => Unlimited;
        public long CompletedTimes => Maximum;
        public bool HighValue;
        public int NpcId;
        public bool IsHighValueTask => HighValue;
        public int PublishNpcId => NpcId;
    }
    sealed class RowTask : PlayerTaskDataWrap
    {
        public long Id;
        public readonly RowInfo Row = new RowInfo();
        public bool Completed, Reward, Navigable = true, IsPinned;
        public int Submissions;
        public override long TaskId => Id;
        public override int TaskClassId => Row.Id;
        public override PlayerTaskDataWrap DataWrap => this;
        public override bool Pinned => IsPinned;
        public override TaskInfo Info() => Row;
        public override bool IsCompletedState() => Completed;
        public override bool IsHandInItemsTask() => throw new NotSupportedException();
        public Dictionary<int,long> Requirements;
        public override Dictionary<int,long> GetNeedHandInItemsDict() => Requirements;
        public override bool CanGetReward(IHomeTaskPlayer player) => Reward;
        public override void InitRewardIconWithProbability(IItemIconManager icons, Transform slot, List<TaskIcon> results) => throw new NotSupportedException();
        public override bool CanFinish(IHomeTaskPlayer player) => throw new NotSupportedException();
        public override bool CanNavigate() => Navigable;
        public override void Navigate(IMapInputSupportHandlerProxy input, INavigateManager navigation, object context) => throw new NotSupportedException();
        public override void Submit(IHomeTaskPlayer player, long count) { if (count != 1) throw new InvalidOperationException(); Submissions++; }
        public override bool ShouldShowCountdown() => false;
        public override TimeSpan? GetRemainTime() => null;
    }
    sealed class RowItem : Zjcs.Official.HomeTaskUI.PlayerItemDataWrap
    { readonly Zjcs.Official.HomeTaskUI.ItemInfo info;
      public RowItem(int id) { info = new Zjcs.Official.HomeTaskUI.ItemInfo { ClassId = id }; }
      public override Zjcs.Official.HomeTaskUI.ItemInfo Info => info; }
    sealed class RowPlayer : IHomeTaskPlayer
    {
        public readonly Dictionary<long,RowTask> Tasks = new Dictionary<long,RowTask>();
        public event Action<PlayerTaskDataWrap> OnTaskAdd;
        public event Action<PlayerTaskDataWrap> OnTaskUpdate;
        public event Action<long> OnTaskRemove;
        public event Action<long> OnDebugTimeOffset;
        public event Action<Zjcs.Official.HomeTaskUI.PlayerItemDataWrap,long,Zjcs.Official.HomeTaskUI.AwardSourceData> OnItemCountUpdate;
        public event Action<long,long> OnCombatRatingChanged;
        public event Action<SubRank> OnSubRankUpdate;
        public event Action<int,int,MapRegionStatus,MapRegionStatus> OnMapStatusUpdate;
        public event Action<int> OnLevelUpdate;
        public int Listeners => OnTaskUpdate?.GetInvocationList().Length ?? 0;
        public void UpdateTask(PlayerTaskDataWrap task) => OnTaskUpdate?.Invoke(task);
        public int ItemListeners => OnItemCountUpdate?.GetInvocationList().Length ?? 0;
        public readonly Dictionary<int,long> Inventory = new Dictionary<int,long>();
        public void UpdateItem(int id) => OnItemCountUpdate?.Invoke(new RowItem(id), 0, null);
        public IEnumerable<PlayerTask> PinTasks() => throw new NotSupportedException();
        public bool IsPinnedTask(long id) => Tasks[id].Pinned;
        public PlayerTask GetTaskData(long id) => Tasks.TryGetValue(id, out var task) ? task : null;
        public bool Gm => false;
        public int Level => 38;
        public long CombatRating => 0;
        public SubRank SubRank => (SubRank)3;
        public long GetItemAmount(int id) => Inventory.TryGetValue(id, out long count) ? count : 0;
        public bool HasItems(Dictionary<int,long> items) => throw new NotSupportedException();
    }
    sealed class RowIcons : IItemIconManager
    {
        public Transform Pool;
        public int Returned;
        public readonly List<TaskRowIconProbe> Goals = new List<TaskRowIconProbe>();
        public TaskIcon GetIcon(int id, Transform parent)
        { var node = new GameObject("Goal icon fixture", typeof(RectTransform)); node.transform.SetParent(parent, false);
          var icon = node.AddComponent<TaskRowIconProbe>(); icon.ClassId = id; Goals.Add(icon); return icon; }
        public void RecycleIcon(TaskIcon icon) { Returned++; icon.gameObject.SetActive(false); icon.transform.SetParent(Pool, false); }
    }
    class RowServices : IHomeTaskRowServices
    {
        sealed class Registration : IDisposable
        {
            readonly RowServices owner;
            bool disposed;
            public Registration(RowServices owner) { this.owner = owner; owner.ConditionsAlive++; }
            public void Dispose() { if (disposed) return; disposed = true; owner.ConditionsAlive--; owner.ConditionsDisposed++; }
        }
        public readonly RowPlayer Events = new RowPlayer();
        public readonly RowIcons Icons = new RowIcons();
        public bool Finished, Continue = true, HandInReady, Limited, Pinnable = true, IsHandIn = true;
        public string JumpKey;
        public int ConditionsAlive, ConditionsDisposed, Populated, Details, HandIns, Dialogs, Navigations, Closed, Pins, Cancels;
        public int NavigationCode;
        public Action Success;
        public readonly List<string> Messages = new List<string>();
        public event Action<int> OnFinishedTaskAdded;
        public int FinishedListeners => OnFinishedTaskAdded?.GetInvocationList().Length ?? 0;
        public void FinishedTask(int id) => OnFinishedTaskAdded?.Invoke(id);
        public IHomeTaskRowInfo Info(PlayerTask task) => ((RowTask)task).Row;
        public IDisposable SubscribeCondition(TaskCondition condition, Action refresh) => new Registration(this);
        public bool CanBePinned(TaskType type) => Pinnable;
        public bool IsFinished(PlayerTask task) => Finished;
        public bool CanContinue(PlayerTask task) => Continue;
        public bool CanHandIn(PlayerTask task) => HandInReady;
        public (long,long) Progress(PlayerTask task) => (2, 5);
        public bool TryPreviewLimit(PlayerTask task, out bool limited) { limited = Limited; return true; }
        public string PreviewLimitDescription(PlayerTask task) => "limit";
        public bool TryJumpKey(PlayerTask task, out string key) { key = JumpKey; return JumpKey != null; }
        public bool IsHandInCondition(TaskCondition condition) => IsHandIn;
        public void HandIn(PlayerTask task) { HandIns++; }
        public void OpenHandInDialog(PlayerTask task) { Dialogs++; }
        public void Navigate(PlayerTask task, Action<int> completed) { Navigations++; completed(NavigationCode); }
        public void PopulateRewardIcons(PlayerTask task, Transform slot, List<TaskIcon> icons, int ignored)
        {
            if (ignored != -1) throw new InvalidOperationException(); Populated++;
            var value = new GameObject("Row award fixture", typeof(RectTransform)); value.transform.SetParent(slot, false);
            icons.Add(value.AddComponent<TaskRowIconProbe>());
        }
        public void CloseParent(GameObject value) { Closed++; }
        public void PinTask(long id, bool force, Action success)
        { if (!force) throw new InvalidOperationException(); Pins++; Success = () => { Events.Tasks[id].IsPinned = true; success(); }; }
        public void CancelPinTasks(List<long> ids, bool invokeByPlayer, Action success)
        { if (invokeByPlayer || ids.Count != 1) throw new InvalidOperationException(); Cancels++; Success = () => { Events.Tasks[ids[0]].IsPinned = false; success(); }; }
        public void SystemMessage(string key) => Messages.Add(key);
        public IHomeTaskPlayer Player => Events;
        public UnityEvent OnTeamUpdate => throw new NotSupportedException();
        public IHomeTaskConditions Conditions => throw new NotSupportedException();
        public IMapInputSupportHandlerProxy mMapInput => null;
        public INavigateManager NavigateManager => null;
        public ITaskHandler TaskHandler => throw new NotSupportedException();
        public IItemIconManager ItemIconManager => Icons;
        public IMyMapPositionHandlerProxy MyMapPositionHandler => throw new NotSupportedException();
        public IHomeTaskGlobalColors GlobalColors => throw new NotSupportedException();
        public IHomeTaskCombatColors CombatRatingConfig => throw new NotSupportedException();
        public object PlanesRank => throw new NotSupportedException();
        public DateTime GetDateTime() => throw new NotSupportedException();
        public double CalcRemainSecond(DateTime end) => throw new NotSupportedException();
        public DateTime GetDailyResetTimeFromDate(DateTime date) => throw new NotSupportedException();
        public Zjcs.Official.HomeTaskUI.MapRegionInfo GetMapRegion(int map, int region) => throw new NotSupportedException();
        public int CalcRankSuppression(SubRank left, SubRank right) => throw new NotSupportedException();
        public int GetCombatRatingLevel(long value, IReadOnlyList<long> values) => throw new NotSupportedException();
        public bool TryCheckTaskLimit(int id, IHomeTaskPlayer player, out TaskLimitResult result) => throw new NotSupportedException();
        public string GetTaskTitleKey(int id) => "task_" + id + "_title";
        public string GetFullName(GameObject value) => value.name;
        public TaskListItem InstantiateTaskItem(GameObject template, Transform parent) => throw new NotSupportedException();
        public void OpenTaskDetail(PlayerTask task) { Details++; }
        public void DebugCompleteTask(List<long> ids) => throw new NotSupportedException();
        public void RefreshAllTasks(bool player) => throw new NotSupportedException();
        public void RefreshLimitTimeTask(long id, bool player) => throw new NotSupportedException();
        public MapRegionLimitStatusRefreshForRankUnlockTime CreateTimedRegionLimitProvider() => throw new NotSupportedException();
    }
    IEnumerator CheckRows()
    {
        var services = new RowServices();
        var task = new RowTask { Id = 7 }; task.Row.Id = 101; services.Events.Tasks.Add(task.Id, task);
        var root = new GameObject("Native task row fixture", typeof(RectTransform)); root.SetActive(false);
        services.Icons.Pool = Node("Icon pool", root.transform).transform; services.Icons.Pool.gameObject.SetActive(false);
        var row = root.AddComponent<TaskRowRuntimeProbe>(); row.Services = services;
        var title = Text("Title", root.transform, ""); SetInherited(row, "myTaskTitle", title);
        var pin = Node("Pin", root.transform).AddComponent<Toggle>(); SetInherited(row, "myPinnedToggle", pin);
        SetInherited(row, "myAwardSlot", Node("Awards", root.transform).transform);
        var detail = Node("Detail", root.transform).AddComponent<Button>(); SetInherited(row, "mDetailBtn", detail);
        var claim = Node("Claim", root.transform).AddComponent<Button>(); SetInherited(row, "mClaimBtn", claim);
        var jump = Node("Jump", root.transform).AddComponent<Button>(); SetInherited(row, "mJumpBtn", jump);
        var handIn = Node("Hand in", root.transform).AddComponent<Button>(); SetInherited(row, "mHandInBtn", handIn);
        var jumpText = Text("Jump text", root.transform, ""); SetInherited(row, "mJumpText", jumpText);
        var limitText = Text("Limit text", root.transform, ""); SetInherited(row, "mConditionLimitDesc", limitText);
        var limitGo = Node("Limit content", root.transform); SetInherited(row, "mConditionLimitGo", limitGo);
        var state = new State(); SetInherited(row, "mStateSwitcher", WorldStateSwitcher<BaseTaskListLiteItem.Status>.FromBindings(root, new[] { state }));
        root.SetActive(true); yield return null;
        detail.onClick.Invoke(); claim.onClick.Invoke(); jump.onClick.Invoke(); handIn.onClick.Invoke();
        Require(services.Details == 0 && task.Submissions == 0 && services.Navigations == 0 && services.HandIns == 0,
            "An unbound original row ignores all button actions");
        row.Show(task);
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.Jump && state.Value == 2 && jumpText.myKey == "condition_Common_jump"
            && title.myKey == "task_101_title", "Original initialized row binds its actual task identity, title and default jump state");
        Require(services.ConditionsAlive == 1 && services.Events.Listeners == 1 && services.FinishedListeners == 1,
            "The original row owns one task listener, finished listener and finish-condition registration");
        services.JumpKey = "specific_jump"; row.RefreshRow();
        Require(jumpText.myKey == "specific_jump", "An original task-specific jump label replaces the common key");
        services.HandInReady = true; row.RefreshRow();
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.HandIn, "Hand-in readiness takes priority over jumping");
        services.HandInReady = false; task.Row.Condition.Met = true; row.RefreshRow();
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.HandIn, "A met finish condition selects the original hand-in state");
        task.Navigable = false; row.RefreshRow();
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.None, "The original navigation gate precedes hand-in presentation");
        task.Reward = true; row.RefreshRow();
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.Claim, "Available rewards precede navigation state");
        services.Continue = false; row.RefreshRow();
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.Abandoned, "Original continuation limits precede reward presentation");
        services.Finished = true; row.RefreshRow();
        Require(row.CurrentStatus == BaseTaskListLiteItem.Status.Finished, "Received state has the original highest nonempty priority");
        services.Finished = false; services.Continue = true; task.Reward = false; task.Navigable = true; task.Row.Condition.Met = false;
        Require(row.ReadProgress() == (2L, 5L), "Processing progress uses the actual task owner");
        task.Completed = true; Require(row.ReadProgress() == (1L, 1L), "A completed row uses the original completed progress pair"); task.Completed = false;
        services.Limited = true; row.RefreshRow();
        int details = services.Details, submissions = task.Submissions, navigations = services.Navigations, handIns = services.HandIns;
        detail.onClick.Invoke(); claim.onClick.Invoke(); jump.onClick.Invoke(); handIn.onClick.Invoke(); pin.isOn = true;
        Require(limitGo.activeSelf && limitText.myKey == "limit" && services.Details == details && task.Submissions == submissions
            && services.Navigations == navigations && services.HandIns == handIns && services.Pins == 0,
            "Original preview limits display feedback and block every row action, including pinning");
        services.Limited = false; row.RefreshRow();
        Require(!limitGo.activeSelf, "Clearing the original preview limit hides its condition feedback");
        detail.onClick.Invoke(); claim.onClick.Invoke();
        Require(services.Details == details + 1 && task.Submissions == submissions + 1, "Native standard-row detail and claim buttons dispatch to their actual owners");
        services.NavigationCode = 11; jump.onClick.Invoke(); services.NavigationCode = 311; jump.onClick.Invoke();
        services.NavigationCode = 42; jump.onClick.Invoke();
        Require(services.Closed == 2 && services.Navigations == navigations + 3, "Only the original navigation result codes close the parent window");
        pin.isOn = true;
        Require(services.Pins == 1 && services.Messages.Count == 0 && !task.IsPinned, "Pin feedback waits for successful completion");
        services.Success(); Require(task.IsPinned && services.Messages[0] == "task_pin_tip", "Successful pinning emits the original feedback key");
        pin.isOn = false; Require(services.Cancels == 1 && services.Messages.Count == 1, "Cancel-pin requests preserve silent invocation and wait for success");
        services.Success(); Require(!task.IsPinned && services.Messages[1] == "task_cancel_pin_tip", "Successful unpinning emits the original feedback key");
        services.IsHandIn = false; handIn.onClick.Invoke();
        Require(services.HandIns == handIns, "A finish condition without hand-in support dispatches no hand-in");
        services.IsHandIn = true; handIn.onClick.Invoke();
        Require(services.HandIns == handIns + 1 && services.Dialogs == 0, "A one-time original task dispatches direct hand-in");
        task.Row.Maximum = 2; handIn.onClick.Invoke(); task.Row.Maximum = 1; task.Row.Unlimited = true; handIn.onClick.Invoke();
        Require(services.Dialogs == 2, "Repeatable and unlimited tasks use the original hand-in dialog path");
        task.Row.Unlimited = false;
        int populated = services.Populated; services.Events.UpdateTask(new RowTask { Id = 999 }); services.FinishedTask(999);
        Require(services.Populated == populated, "Unrelated task events do not refresh a pooled row");
        services.Events.UpdateTask(task); services.FinishedTask(task.TaskClassId);
        Require(services.Populated == populated + 2 && services.Icons.Returned > 0, "Matching task events refresh awards through the owning icon pool");
        var second = new RowTask { Id = 8 }; second.Row.Id = 102; services.Events.Tasks.Add(second.Id, second);
        int disposed = services.ConditionsDisposed; row.Show(second);
        Require(services.ConditionsAlive == 1 && services.ConditionsDisposed == disposed + 1 && title.myKey == "task_102_title",
            "Rebinding a pooled row disposes the old condition registration before binding the new identity");
        root.SetActive(false);
        Require(services.ConditionsAlive == 0 && services.Events.Listeners == 0 && services.FinishedListeners == 0,
            "Deactivation releases the original condition and player-event ownership");
        root.SetActive(true); yield return null;
        Require(services.ConditionsAlive == 1 && services.Events.Listeners == 1 && services.FinishedListeners == 1,
            "Reactivation restores exactly one set of original listeners");
        services.Pinnable = false; row.RefreshRow();
        Require(!pin.gameObject.activeSelf, "Task types outside the original pin allowlist hide the toggle");
        root.SetActive(false); Object.Destroy(root); yield return null;
        Require(services.ConditionsAlive == 0 && services.Events.Listeners == 0 && services.FinishedListeners == 0,
            "Destroying the row leaves no condition or task callbacks");
    }
}
