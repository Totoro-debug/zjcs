using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using TaskCondition = Zjcs.Official.HomeTaskUI.ICondition;

public sealed partial class HomeTaskPanelValidationDriver
{
    sealed class ListCondition : TaskCondition
    {
        readonly bool value;
        public ListCondition(bool value) { this.value = value; }
        public override ConditionType Type => ConditionType.Other;
        public override bool IsMet(DataHub data) => value;
        public override bool IsMet(IHomeTaskPlayer player) => value;
        public override (long,long) GetProgress(DataHub data) => throw new NotSupportedException();
        public override ConditionDescComponent GetDescComponent(DataHub data, object context, string metColor, string notMetColor)
            => throw new NotSupportedException();
    }
    sealed class ListInfo : TaskInfo
    {
        readonly TaskCondition display;
        public ListInfo(bool visible) { display = new ListCondition(visible); }
        public override TaskCondition DisplayCondition => display;
        public override TaskCondition FinishCondition => throw new NotSupportedException();
        public override bool IsAllowTrace => throw new NotSupportedException();
        public override bool ShowProgressBar => throw new NotSupportedException();
        public override int Order => throw new NotSupportedException();
        public override bool AutoTracing => throw new NotSupportedException();
        public override ITaskTraceTarget GetTaskTraceTarget() => throw new NotSupportedException();
    }
    sealed class ListTask : PlayerTaskDataWrap
    {
        readonly int id;
        readonly ListInfo info;
        public readonly TaskType Type;
        public ListTask(int id, TaskType type, bool visible = true) { this.id = id; Type = type; info = new ListInfo(visible); }
        public override long TaskId => id;
        public override int TaskClassId => id;
        public override PlayerTaskDataWrap DataWrap => this;
        public override bool Pinned => false;
        public override TaskInfo Info() => info;
        public override bool IsCompletedState() => throw new NotSupportedException();
        public override bool IsHandInItemsTask() => throw new NotSupportedException();
        public override Dictionary<int,long> GetNeedHandInItemsDict() => throw new NotSupportedException();
        public override bool CanGetReward(IHomeTaskPlayer player) => throw new NotSupportedException();
        public override void InitRewardIconWithProbability(IItemIconManager icons, Transform slot, List<ItemIcon> results) => throw new NotSupportedException();
        public override bool CanFinish(IHomeTaskPlayer player) => throw new NotSupportedException();
        public override bool CanNavigate() => throw new NotSupportedException();
        public override void Navigate(IMapInputSupportHandlerProxy input, INavigateManager navigation, object context) => throw new NotSupportedException();
        public override void Submit(IHomeTaskPlayer player, long count) => throw new NotSupportedException();
        public override bool ShouldShowCountdown() => throw new NotSupportedException();
        public override TimeSpan? GetRemainTime() => throw new NotSupportedException();
    }
    sealed class ListServices : IHomeTaskListServices
    {
        public readonly List<ListTask> Records = new List<ListTask>();
        public IHomeTaskPlayer Player { get; } = new Player();
        public IEnumerable<PlayerTask> Tasks => Records;
        public TaskType TaskTypeOf(PlayerTask task) => ((ListTask)task).Type;
        public int CompareTasks(PlayerTask left, PlayerTask right) => left.TaskClassId.CompareTo(right.TaskClassId);
    }
    static void SetInherited(object target, string field, object value)
    {
        for (var type = target.GetType(); type != null; type = type.BaseType) {
            var binding = type.GetField(field, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
            if (binding != null) { binding.SetValue(target, value); return; }
        }
        throw new MissingFieldException(target.GetType().Name, field);
    }
    static RectTransform ListNode(string name, Transform parent, Vector2 size)
    { var value = (RectTransform)Node(name, parent).transform; value.sizeDelta = size; return value; }
    IEnumerator CheckLists()
    {
        var services = new ListServices();
        for (int i = 20; i >= 1; i--) services.Records.Add(new ListTask(i, TaskType.Normal));
        services.Records.Add(new ListTask(900, TaskType.Normal, false));
        services.Records.Add(new ListTask(103, TaskType.Branch));
        services.Records.Add(new ListTask(101, TaskType.Branch));
        services.Records.Add(new ListTask(102, TaskType.Branch));
        services.Records.Add(new ListTask(800, TaskType.Weekly));
        var root = new GameObject("Native task list controller fixture", typeof(RectTransform)); root.SetActive(false);
        var canvas = root.AddComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        var scope = ListNode("List", root.transform, new Vector2(600, 200));
        var viewport = ListNode("Viewport", scope, new Vector2(600, 200)); viewport.gameObject.AddComponent<RectMask2D>();
        var content = ListNode("Content", viewport, new Vector2(600, 0));
        content.anchorMin = content.anchorMax = content.pivot = new Vector2(0, 1);
        var layout = content.gameObject.AddComponent<VerticalLayoutGroup>();
        layout.childControlHeight = layout.childControlWidth = true;
        layout.childForceExpandHeight = false; layout.childForceExpandWidth = true; layout.spacing = 4;
        content.gameObject.AddComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;
        var scroll = scope.gameObject.AddComponent<LoopVerticalScrollRectMulti>(); scroll.content = content; scroll.viewport = viewport;
        scroll.horizontal = false; scroll.vertical = true; scroll.inertia = false;
        var templates = ListNode("Templates", scope, Vector2.one); templates.gameObject.SetActive(false);
        var title = ListNode("Title", templates, new Vector2(600, 40)); title.gameObject.AddComponent<TaskListTitleProbe>();
        title.gameObject.AddComponent<LayoutElement>().preferredHeight = 40;
        var cell = ListNode("Cell", templates, new Vector2(600, 50)); cell.gameObject.AddComponent<TaskListCellProbe>();
        cell.gameObject.AddComponent<LayoutElement>().preferredHeight = 50;
        scroll.DefaultPrefabSource = new LoopScrollMultiPrefabSource {
            Prefabs = new List<GameObject> { title.gameObject, cell.gameObject, cell.gameObject, cell.gameObject, cell.gameObject, cell.gameObject }
        };
        int creates = 0;
        scroll.InstantiatePrefab = (prefab, parent, world) => { creates++; return Object.Instantiate(prefab, parent, world); };
        var list = scope.gameObject.AddComponent<TaskListRuntimeProbe>(); list.Services = services; list.LoopScroll = scroll;
        var empty = new State(); SetInherited(list, "mEmptyStateSwitcher", WorldStateSwitcher<bool>.FromBindings(scope.gameObject, new[] { empty }));
        root.SetActive(true); list.Init();
        list.Show(new[] { TaskType.Normal, TaskType.Branch });
        for (int i = 0; i < 4; i++) yield return null;
        Require(scroll.totalCount == 25 && empty.Value == 0,
            "Original list excludes a hidden and a different-type task, adds group titles, and clears the empty state");
        var snapshot = list.Snapshot();
        Require(snapshot.Count == 25 && snapshot[0].TaskItemType == TaskItemType.Title
            && snapshot[1].TaskItemType == TaskItemType.Normal && snapshot[21].TaskItemType == TaskItemType.Title
            && snapshot[22].TaskItemType == TaskItemType.Branch,
            "Original grouped rows retain their typed prefab indices");
        var itemProbe = Object.Instantiate(cell.gameObject, templates, false).GetComponent<TaskListCellProbe>();
        snapshot[1].ProvideFunc(itemProbe.transform, 1); int first = itemProbe.ClassId;
        snapshot[20].ProvideFunc(itemProbe.transform, 20); int last = itemProbe.ClassId;
        snapshot[22].ProvideFunc(itemProbe.transform, 22);
        Require(first == 1 && last == 20 && itemProbe.ClassId == 101,
            "Task data rows use the host's original sort separately within each type");
        var titleProbe = Object.Instantiate(title.gameObject, templates, false).GetComponent<TaskListTitleProbe>();
        snapshot[21].ProvideFunc(titleProbe.transform, 21);
        Require(titleProbe.Type == TaskType.Branch, "Original title callback receives its own selected type");
        Require(content.childCount > 0 && content.childCount < scroll.totalCount && creates < scroll.totalCount,
            "Actual native loop scroll creates only visible cells rather than eagerly instantiating every task");
        TaskListCellProbe.Cleared = TaskListCellProbe.ClearedActive = 0;
        int beforeCreates = creates;
        list.Show(new[] { TaskType.Normal, TaskType.Branch });
        for (int i = 0; i < 4; i++) yield return null;
        Require(TaskListCellProbe.Cleared > 0 && TaskListCellProbe.ClearedActive == 0,
            "Actual pooled task cells deactivate and return to their pool before the original clear callback");
        Require(creates == beforeCreates, "Refreshing the same list reuses its native cell pool");
        scroll.verticalNormalizedPosition = .7f;
        for (int i = 0; i < 4; i++) yield return null;
        float position = scroll.verticalNormalizedPosition;
        Require(position > .1f && position < .95f, "Actual native loop scroll reaches an interior list position");
        list.Show(new[] { TaskType.Normal, TaskType.Branch });
        for (int i = 0; i < 4; i++) yield return null;
        Require(Mathf.Abs(scroll.verticalNormalizedPosition - position) < .08f,
            "Refreshing an unchanged original type set restores the user's scroll position");
        list.Show(new[] { TaskType.Normal });
        for (int i = 0; i < 4; i++) yield return null;
        Require(scroll.totalCount == 20 && list.Snapshot().Values.All(value => value.TaskItemType == TaskItemType.Normal),
            "A single selected type omits group title rows");
        Require(Mathf.Abs(scroll.verticalNormalizedPosition) < .08f, "Removing a selected type resets to the original zero normalized position");
        services.Records.Clear(); list.Show(new[] { TaskType.Normal });
        for (int i = 0; i < 4; i++) yield return null;
        Require(scroll.totalCount == 0 && content.childCount == 0 && empty.Value == 1,
            "An empty original source returns every cell and shows its empty state");
        services.Records.Add(new ListTask(1, TaskType.Weekly)); list.Show(new[] { TaskType.Weekly });
        for (int i = 0; i < 4; i++) yield return null;
        Require(scroll.totalCount == 1 && list.Snapshot()[0].TaskItemType == TaskItemType.Daily,
            "Weekly tasks use the original Daily cell category");
        list.Clear();
        Require(scroll.totalCount == 0 && content.childCount == 0, "Explicit original list clearing returns all active cells");
        root.SetActive(false); Object.Destroy(root); yield return null;
    }
}
