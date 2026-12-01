using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

public sealed partial class HomeTaskPanelValidationDriver
{
    sealed class DelegateListServices : IHomeDelegateTaskListServices
    {
        public DelegateRowServices Rows;
        public readonly HashSet<long> Received = new HashSet<long>();
        public int Comparisons;
        public IHomeTaskPlayer Player => Rows.Player;
        public IEnumerable<PlayerTask> Tasks => Rows.Events.Tasks.Values;
        public TaskType TaskTypeOf(PlayerTask task) => ((RowTask)task).Row.Type;
        public int CompareTasks(PlayerTask left, PlayerTask right) => throw new InvalidOperationException("Delegate list must use its own comparer.");
        public bool IsReceived(PlayerTask task) => Received.Contains(task.TaskId);
        public int CompareDelegateTasks(PlayerTask left, PlayerTask right) { Comparisons++; return right.TaskId.CompareTo(left.TaskId); }
    }
    IEnumerator CheckDelegateListFromTemplate(GameObject template, DelegateRowServices rows)
    {
        var services = new DelegateListServices { Rows = rows };
        for (int i = 0; i < 12; i++) {
            var task = new RowTask { Id = 1000 + i, Requirements = new Dictionary<int,long> { [100] = 5 } };
            task.Row.Id = 600 + i; task.Row.NpcId = 101; task.Row.Type = TaskType.Delegate;
            task.Row.Display = new ListCondition(i != 1); rows.Events.Tasks.Add(task.Id, task);
        }
        services.Received.Add(1000);
        var root = new GameObject("Native delegate loop fixture", typeof(RectTransform)); root.SetActive(false);
        root.AddComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
        var scope = ListNode("Delegate list", root.transform, new Vector2(600, 300));
        var viewport = ListNode("Viewport", scope, new Vector2(600, 300)); viewport.gameObject.AddComponent<RectMask2D>();
        var content = ListNode("Content", viewport, new Vector2(600, 0));
        content.anchorMin = content.anchorMax = content.pivot = new Vector2(0, 1);
        var layout = content.gameObject.AddComponent<VerticalLayoutGroup>();
        layout.childControlHeight = layout.childControlWidth = true; layout.childForceExpandHeight = false; layout.childForceExpandWidth = true;
        content.gameObject.AddComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;
        var templates = ListNode("Templates", root.transform, Vector2.one); templates.gameObject.SetActive(false);
        // The fixture builds the source dictionary in memory. Bind its original
        // serialized buffer too, so Unity cloning sees the same native contract.
        var group = template.GetComponentInChildren<NpcFriendshipLevelShowGroup>(true);
        var dictionary = (MonoDictionary<FriendshipShowStyle,NpcFriendshipLevelShow>)typeof(NpcFriendshipLevelShowGroup)
            .GetField("mLevelShowDict", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(group);
        Set(dictionary, "mSerializeBuffer", dictionary.Select(pair => new MonoKeyValuePair<FriendshipShowStyle,NpcFriendshipLevelShow>
            { Key = pair.Key, Value = pair.Value }).ToList());
        template.transform.SetParent(templates, false); template.SetActive(true);
        template.AddComponent<LayoutElement>().preferredHeight = 150;
        ((RectTransform)template.transform).sizeDelta = new Vector2(600, 150);
        var scroll = scope.gameObject.AddComponent<DelegateTaskScrollRect>(); scroll.content = content; scroll.viewport = viewport;
        scroll.horizontal = false; scroll.vertical = true; scroll.inertia = false;
        scroll.DefaultPrefabSource = new LoopScrollMultiPrefabSource {
            Prefabs = new List<GameObject> { null, null, null, null, template }
        };
        int creates = 0;
        scroll.InstantiatePrefab = (prefab, parent, world) => {
            creates++; var clone = Object.Instantiate(prefab, parent, world);
            clone.GetComponent<TaskListLiteItemForDelegateTask>().Services = rows;
            foreach (var friendship in clone.GetComponentsInChildren<NpcFriendshipLevelShow>(true)) friendship.Configure(rows.Friendship);
            foreach (var text in clone.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = key => key;
            return clone;
        };
        var list = scope.gameObject.AddComponent<TaskDelegateListRuntimeProbe>(); list.Services = services; list.LoopScroll = scroll;
        list.ShowSequence = Node("Original sequence", scope).AddComponent<ListItemShowSequence>(); Set(list.ShowSequence, "mShowInterval", .01f);
        var empty = new State(); SetInherited(list, "mEmptyStateSwitcher", WorldStateSwitcher<bool>.FromBindings(scope.gameObject, new[] { empty }));
        root.SetActive(true); list.Init(); list.Show(new[] { TaskType.Delegate });
        Require(scroll.totalCount == 10 && services.Comparisons > 0 && empty.Value == 0
            && list.Snapshot().Values.All(value => value.TaskItemType == TaskItemType.Delegate),
            "The original delegate list applies visibility and received filtering, its distinct comparer and delegate-only prefab index");
        bool initiallyQueued = list.ShowSequence.CanShow();
        yield return new WaitForSeconds(.5f);
        var cells = content.GetComponentsInChildren<TaskListLiteItemForDelegateTask>(true);
        Require(cells.Length > 0 && cells.Length < scroll.totalCount && creates < scroll.totalCount,
            "The actual delegate scroll instantiates a visible subset of real original delegate row controllers");
        Require(initiallyQueued && !list.ShowSequence.CanShow() && cells.All(cell => cell.gameObject.activeSelf),
            "First entry queues real delegate rows and the shared original sequence restores their active state");
        Require(cells.Max(cell => cell.MyData.TaskId) == 1011 && cells.All(cell => cell.MyData.TaskId >= 1002),
            "The actual visible delegate cells use the distinct host sort and exclude hidden/received instances");
        Require(rows.Events.ItemListeners == cells.Length && rows.Friendship.Listeners == cells.Length,
            "Only active visible delegate cells own inventory and formal partner subscriptions");
        int before = creates; list.Show(new[] { TaskType.Delegate });
        Require(!list.ShowSequence.CanShow(), "A subsequent refresh does not replay the first-entry sequence");
        yield return new WaitForSeconds(.1f);
        Require(creates == before, "Refreshing the actual delegate list reuses its original row pool");
        var changed = content.GetComponentsInChildren<TaskListLiteItemForDelegateTask>(true).First();
        long removed = changed.MyData.TaskId; services.Received.Add(removed); list.Show(new[] { TaskType.Delegate });
        yield return new WaitForSeconds(.1f);
        Require(scroll.totalCount == 9 && content.GetComponentsInChildren<TaskListLiteItemForDelegateTask>(true).All(cell => cell.MyData.TaskId != removed),
            "A received instance disappears on refresh and pooled rows bind their new instance identities");
        list.Clear();
        Require(content.childCount == 0 && rows.Events.ItemListeners == 0 && rows.Friendship.Listeners == 0 && !list.ShowSequence.CanShow(),
            "Clearing the delegate list returns real rows and releases target/partner listeners and queued entrance items");
        root.SetActive(false); root.SetActive(true); list.Show(new[] { TaskType.Delegate });
        Require(list.ShowSequence.CanShow(), "Reopening the original delegate list reinstates its first-entry sequence");
        list.Clear(); root.SetActive(false);
        // Preserve the caller's original template and its resource-lifetime check.
        template.SetActive(false); template.transform.SetParent(null, false);
        Object.Destroy(root); yield return null;
        Require(rows.Events.ItemListeners == 0 && rows.Friendship.Listeners == 0,
            "Destroying the actual delegate list leaves no row or partner subscriptions");
    }
}
