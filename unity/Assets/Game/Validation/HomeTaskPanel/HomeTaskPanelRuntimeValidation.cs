using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using TMPro;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using TaskItem = Zjcs.Official.HomeTaskUI.PlayerItemDataWrap;
using TaskAward = Zjcs.Official.HomeTaskUI.AwardSourceData;

// Controller and existing native-widget behavior in actual Editor play mode.
// The fixture does not stand in for the recovered prefab, font or artwork.
[InitializeOnLoad]
public static class HomeTaskPanelRuntimeValidation
{
    const string Active = "Zjcs.HomeTaskPanelValidation.Active";
    static bool running;
    static HomeTaskPanelRuntimeValidation() { EditorApplication.update += Update; }
    public static void Run()
    {
        string project = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_TASK_PANEL_PROJECT"));
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        string repository = Path.GetFullPath(Path.Combine(work, "..", "..", ".."));
        if (Path.GetFullPath(Application.dataPath) != Path.Combine(project, "Assets")
            || !project.StartsWith(Path.Combine(repository, "output", "validation") + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
            || !File.Exists(Path.Combine(work, ".zjcs-validation.json")))
            throw new InvalidOperationException("Require the owned isolated validation project and result directory.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
        EditorApplication.EnterPlaymode();
    }
    static void Update()
    {
        if (!SessionState.GetBool(Active, false)) return;
        if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Active + ".Deadline", 0)) {
            Finish(1, "Task panel controller play-mode validation timed out.", 0); return;
        }
        if (running || !EditorApplication.isPlaying || EditorApplication.isCompiling) return;
        running = true;
        new GameObject("Task panel controller validation").AddComponent<HomeTaskPanelValidationDriver>();
    }
    public static void Finish(int exit, string error, int checks)
    {
        SessionState.SetBool(Active, false);
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string escaped = error == null ? "null" : "\"" + error.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "\\r").Replace("\n", "\\n") + "\"";
        File.WriteAllText(Path.Combine(work, "task-panel-result.json"), "{\"passed\":" + (exit == 0 ? "true" : "false")
            + ",\"checks\":" + checks + ",\"error\":" + escaped
            + ",\"scope\":\"Original pagination, native loop-list reuse and common row controller lifetimes/actions; fixture task/window/reward services; no recovered prefab rendering or building acceptance\"}");
        if (exit == 0) Debug.Log("HOME_TASK_PANEL_CONTROLLERS_PASSED " + checks);
        else Debug.LogError(error);
        EditorApplication.Exit(exit);
    }
}

public sealed class TaskPanelTextSink : TextMeshProUGUI
{
    // Text data only; full recovered-font rendering is validated with the prefab.
    protected override void Awake() { }
    protected override void OnEnable() { }
    protected override void OnDisable() { }
    protected override void OnDestroy() { }
}

public sealed class TaskPanelListProbe : MonoBehaviour, ITaskPartialList
{
    public int Inits, Shows, Clears;
    public TaskType[] Types;
    public bool ActiveWhenCleared;
    public void Init() { Inits++; }
    public void Show(TaskType[] types) { Types = types.ToArray(); Shows++; }
    public void Clear() { ActiveWhenCleared = gameObject.activeInHierarchy; Clears++; }
}

public sealed partial class HomeTaskPanelValidationDriver : MonoBehaviour
{
    sealed class Player : IHomeTaskPlayer
    {
        public event Action<PlayerTaskDataWrap> OnTaskAdd;
        public event Action<PlayerTaskDataWrap> OnTaskUpdate;
        public event Action<long> OnTaskRemove;
        public event Action<long> OnDebugTimeOffset;
        public event Action<TaskItem, long, TaskAward> OnItemCountUpdate;
        public event Action<long,long> OnCombatRatingChanged;
        public event Action<SubRank> OnSubRankUpdate;
        public event Action<int,int,MapRegionStatus,MapRegionStatus> OnMapStatusUpdate;
        public event Action<int> OnLevelUpdate;
        public int Listeners => (OnTaskAdd?.GetInvocationList().Length ?? 0) + (OnTaskUpdate?.GetInvocationList().Length ?? 0)
            + (OnTaskRemove?.GetInvocationList().Length ?? 0);
        public void Add() => OnTaskAdd?.Invoke(null);
        public void UpdateTask() => OnTaskUpdate?.Invoke(null);
        public void Remove() => OnTaskRemove?.Invoke(1);
        public IEnumerable<PlayerTask> PinTasks() => throw Unexpected();
        public bool IsPinnedTask(long id) => throw Unexpected();
        public PlayerTask GetTaskData(long id) => throw Unexpected();
        public bool Gm => throw Unexpected();
        public int Level => throw Unexpected();
        public long CombatRating => throw Unexpected();
        public SubRank SubRank => throw Unexpected();
        public long GetItemAmount(int id) => throw Unexpected();
        public bool HasItems(Dictionary<int,long> items) => throw Unexpected();
        static Exception Unexpected() => new InvalidOperationException("Unexpected task-player boundary in pagination fixture.");
    }
    sealed class Services : IHomeTaskPanelServices
    {
        public readonly Player Events = new Player();
        public readonly HashSet<TaskType> Limited = new HashSet<TaskType>();
        public readonly Dictionary<TaskType,int> Counts = new Dictionary<TaskType,int>();
        public bool Received;
        public int Remaining = 4;
        public string Rule;
        public IHomeTaskPlayer Player => Events;
        public bool IsTaskFunctionLimited(TaskType type) => Limited.Contains(type);
        public int TaskCount(TaskType type) => Counts.TryGetValue(type, out int count) ? count : 0;
        public bool IsReceived(PlayerTaskDataWrap task) => Received;
        public int DelegateRemainingCount => Remaining;
        public int DelegateInitialCount => 4;
        public string TaskTypeTitleKey(TaskType type) => type.ToString();
        public void ShowRule(string key) { Rule = key; }
        public string GetFullName(GameObject value) => value.name;
        public string DescribeTaskTypes(TaskType[] types) => string.Join(",", types);
    }
    sealed class State : IWorldStateConfig
    {
        public int Value = -1;
        public void SetState(WorldStateConfigValue value) { Value = value; }
        public void Clear() { }
    }
    int checks, errors;
    static void Set(object owner, string field, object value)
    {
        var binding = owner.GetType().GetField(field, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
        if (binding == null) throw new MissingFieldException(owner.GetType().Name, field);
        binding.SetValue(owner, value);
    }
    static void Switcher(object owner, string field, State state, GameObject root)
    {
        Type type = owner.GetType().GetField(field, BindingFlags.Instance | BindingFlags.NonPublic).FieldType;
        Set(owner, field, type.GetMethod("FromBindings").Invoke(null, new object[] { root, new IWorldStateConfig[] { state } }));
    }
    static GameObject Node(string name, Transform parent)
    {
        var value = new GameObject(name, typeof(RectTransform)); value.transform.SetParent(parent, false); return value;
    }
    static WorldMultiLanguageText Text(string name, Transform parent, string key)
    {
        var value = Node(name, parent); value.AddComponent<TaskPanelTextSink>().enabled = false;
        var text = value.AddComponent<WorldMultiLanguageText>(); text.myKey = key;
        text.Localizer = input => input == "quota" ? "{0}/{1}" : input;
        return text;
    }
    void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); checks++; }
    void Observe(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    IEnumerator Start()
    {
        AudioListener.volume = 0;
        Application.logMessageReceived += Observe;
        var steps = Check();
        while (true) {
            object current;
            try { if (!steps.MoveNext()) break; current = steps.Current; }
            catch (Exception error) { HomeTaskPanelRuntimeValidation.Finish(1, error.ToString(), checks); yield break; }
            yield return current;
        }
        HomeTaskPanelRuntimeValidation.Finish(errors == 0 ? 0 : 1, errors == 0 ? null : "Unexpected controller errors: " + errors, checks);
    }
    IEnumerator Check()
    {
        var services = new Services();
        var root = new GameObject("TaskPanel controller fixture", typeof(RectTransform)); root.SetActive(false);
        var tabsGo = Node("TabGroup", root.transform); var group = tabsGo.AddComponent<WorldTabGroup>();
        // TaskPanel's original serialized TabGroup order and type membership.
        var types = new[] { new[] { TaskType.Daily }, new[] { TaskType.Weekly },
            new[] { TaskType.Main, TaskType.Normal, TaskType.Event, TaskType.Profession, TaskType.Branch },
            new[] { TaskType.Delegate }, new[] { TaskType.AchievementTitle } };
        var tabs = new List<WorldTabItem>();
        foreach (var values in types) {
            var node = Node("Tab " + values[0], tabsGo.transform);
            var tab = node.AddComponent<WorldTabItem>(); tab.SetGroup(group);
            node.AddComponent<TaskTab>().TaskTypes = values.ToList(); tabs.Add(tab);
        }
        tabs[0].SetIsOnWithoutNotify(true, true);
        var usualGo = Node("Usually", root.transform); usualGo.SetActive(false);
        var usualList = usualGo.AddComponent<TaskPanelListProbe>();
        var usual = usualGo.AddComponent<TaskSubPanelForUsually>(); usual.Services = services; usual.TaskPartialListGo = usualGo;
        var usualState = new State(); var usualType = new State();
        Switcher(usual, "mStateSwitcher", usualState, root); Switcher(usual, "mTaskTypeLimitSwitcher", usualType, root);
        var delegateGo = Node("Delegate", root.transform); delegateGo.SetActive(false);
        var delegateList = delegateGo.AddComponent<TaskPanelListProbe>();
        var commission = delegateGo.AddComponent<TaskSubPanelForDelegateTask>(); commission.Services = services;
        commission.TaskPartialListGo = delegateGo;
        commission.TitleText = Text("Quota", delegateGo.transform, "quota");
        commission.TitleGrayText = Text("Quota gray", delegateGo.transform, "quota");
        commission.RuleBtn = Node("Rule", delegateGo.transform).AddComponent<Button>();
        var delegateState = new State(); Switcher(commission, "mStateSwitcher", delegateState, root);
        var honorGo = Node("Honor", root.transform); honorGo.SetActive(false);
        var honorList = honorGo.AddComponent<TaskPanelListProbe>();
        var honor = honorGo.AddComponent<BaseTaskSubPanel>(); honor.Services = services; honor.TaskPartialListGo = honorGo;
        var title = Node("Title", root.transform).AddComponent<PanelTitle>(); title.TitleTxt = Text("Text", title.transform, "");
        var panel = root.AddComponent<TaskPanel>(); panel.Services = services;
        panel.mTabGroupGo = tabsGo; panel.mTabToggleGroup = group; panel.mUsusalySubPanel = usual;
        panel.mDelegateTaskSubPanel = commission; panel.mHonorTitleSubPanel = honor; Set(panel, "mTitle", title);
        var panelState = new State(); Switcher(panel, "mStateSwitcher", panelState, root);
        int notifications = 0;
        var subscription = panel.OnCurrentTaskTypeChanged.Subscribe(() => notifications++);
        root.SetActive(true); yield return null;
        Require(usualList.Inits == 1 && delegateList.Inits == 1 && honorList.Inits == 1,
            "Original Awake initializes all three list owners exactly once");
        Require(panel.ContainsCurrentTaskType(TaskType.Daily) && usualGo.activeSelf && !delegateGo.activeSelf && !honorGo.activeSelf
            && title.TitleTxt.myKey == "Daily" && panelState.Value == 1 && notifications == 1,
            "The first available original tab controls title, state and visible subpanel");
        Require(usualState.Value == 1 && usualType.Value == 1 && usualList.Types.SequenceEqual(new[] { TaskType.Daily }),
            "An empty daily type uses its original empty state and list type");
        Require(services.Events.Listeners == 5 && tabsGo.activeSelf, "Panel and usual subpanel own their original event subscriptions");
        var system = new GameObject("Task panel validation events").AddComponent<EventSystem>();
        tabs[3].OnPointerClick(new PointerEventData(system) { button = PointerEventData.InputButton.Left });
        yield return null;
        Require(panel.ContainsCurrentTaskType(TaskType.Delegate) && delegateGo.activeSelf && !usualGo.activeSelf && !honorGo.activeSelf
            && title.TitleTxt.myKey == "Delegate" && panelState.Value == 6,
            "Injected native tab click selects the original delegate subpanel");
        Require(usualList.ActiveWhenCleared && services.Events.Listeners == 3,
            "Original closing clears the active list before hiding and unsubscribes the usual subpanel");
        Require(commission.TitleText.Text == "4/4" && commission.TitleGrayText.Text == "4/4" && delegateState.Value == 1,
            "Both original delegate quota text nodes and the enabled state receive the same counts");
        commission.RuleBtn.onClick.Invoke();
        Require(services.Rule == "CommissionTaskRule", "The actual rule button dispatches the original commission rule key");
        services.Remaining = 0; panel.SwitchToTab(TaskType.Delegate);
        Require(commission.TitleText.Text == "0/4" && commission.TitleGrayText.Text == "0/4" && delegateState.Value == 0,
            "Resetting an already selected tab refreshes both quota labels and their exhausted state");
        int before = delegateList.Shows;
        services.Received = false; services.Events.UpdateTask();
        Require(delegateList.Shows == before, "A processing update does not spuriously rebuild the whole panel");
        services.Received = true; services.Events.UpdateTask();
        Require(delegateList.Shows == before + 1, "A received update refreshes the selected original list");
        before = delegateList.Shows; services.Events.Add(); services.Events.Remove();
        Require(delegateList.Shows == before + 2, "Actual add and remove events refresh the selected list");
        panel.SwitchToTab(TaskType.Normal);
        Require(usualList.Types.SequenceEqual(types[2]) && panelState.Value == 0 && title.TitleTxt.myKey == "Normal",
            "The original combined normal tab preserves all five types and chooses the Normal title");
        services.Counts[TaskType.Branch] = 1; panel.SwitchToTab(TaskType.Normal);
        Require(usualState.Value == 0, "A task in any selected original type clears the usual empty state");
        panel.SwitchToTab(TaskType.AchievementTitle);
        Require(honorGo.activeSelf && !usualGo.activeSelf && !delegateGo.activeSelf && panelState.Value == 35,
            "The honor tab has its original subpanel priority");
        Require(!tabs[3].GetComponent<TaskTab>().Parser("Delegate") && !tabs[3].GetComponent<TaskTab>().Parser(TaskType.Daily),
            "A native task anchor rejects wrong object types and unconfigured task types");
        Require(tabs[3].GetComponent<TaskTab>().Parser(TaskType.Delegate) && delegateGo.activeSelf,
            "A matching typed native anchor switches its real tab");
        root.SetActive(false); yield return null;
        Require(services.Events.Listeners == 0, "Closing the panel removes its task subscriptions");
        before = delegateList.Shows; services.Events.Add(); services.Events.Remove(); services.Events.UpdateTask();
        Require(delegateList.Shows == before, "Closed controllers receive no subsequent task notifications");
        services.Limited.Add(TaskType.Daily); services.Limited.Add(TaskType.Weekly); services.Limited.Add(TaskType.Delegate);
        root.SetActive(true); yield return null;
        Require(!tabs[0].gameObject.activeSelf && !tabs[1].gameObject.activeSelf && !tabs[3].gameObject.activeSelf
            && panel.ContainsCurrentTaskType(TaskType.Normal) && usualGo.activeSelf,
            "Reopening reevaluates real function limits and selects the first available original tab");
        root.SetActive(false); services.Limited.Clear();
        foreach (TaskType type in Enum.GetValues(typeof(TaskType))) if (type != TaskType.Delegate) services.Limited.Add(type);
        root.SetActive(true); yield return null;
        Require(!tabsGo.activeSelf && delegateGo.activeSelf && panel.ContainsCurrentTaskType(TaskType.Delegate),
            "A single available original type hides the tab group while keeping its content interactive");
        Require(usualList.Inits == 1 && delegateList.Inits == 1 && honorList.Inits == 1,
            "Repeated opening does not reinitialize list pools");
        root.SetActive(false); subscription.Dispose(); Object.Destroy(root); Object.Destroy(system.gameObject);
        yield return null;
        Require(services.Events.Listeners == 0, "Destroying the tested controller leaves no player event listeners");
        var lists = CheckLists();
        while (lists.MoveNext()) yield return lists.Current;
        var rows = CheckRows();
        while (rows.MoveNext()) yield return rows.Current;
        var widgets = CheckWidgets();
        while (widgets.MoveNext()) yield return widgets.Current;
        var delegates = CheckDelegateRows();
        while (delegates.MoveNext()) yield return delegates.Current;
    }
}
