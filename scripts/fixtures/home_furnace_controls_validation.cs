using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using Zjcs.Official.HomeFurnaceUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Validation.HomeCommon;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class HomeFurnaceControlsValidation
{
    public static readonly FurnaceFunctionType[] Limits = FurnaceHostProbe.Limits;
    private const string Active = "Zjcs.HomeFurnaceControls.Active";
    private static int checks;
    private static readonly List<GameObject> live = new List<GameObject>();
    static HomeFurnaceControlsValidation() {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active, false)) return;
            HomeValidationRuntime.Begin(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), Active, "result.json",
                "HOME_FURNACE_CONTROLS_PASSED", RunChecks, () => checks, () => {
                    foreach (var root in live) if (root) Object.DestroyImmediate(root); live.Clear();
                });
        };
    }
    public static void Run() {
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    private static void Require(bool value, string message) {
        if (!value) throw new InvalidOperationException(message); checks++;
    }
    private static FieldInfo Field(Type type, string name) {
        for (; type != null; type = type.BaseType) {
            var field = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
            if (field != null) return field;
        }
        throw new MissingFieldException(name);
    }
    private static void Set(object target, string name, object value) => Field(target.GetType(), name).SetValue(target, value);
    private static object Get(object target, string name) => Field(target.GetType(), name).GetValue(target);
    private static void Invoke(object target, string name) => target.GetType().GetMethod(name,
        BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).Invoke(target, null);

    private sealed class Host
    {
        public GameObject Root, Achievement;
        public Component Panel;
        public WorldTabGroup Group;
        public WorldTabItem[] Tabs;
        public object State, GemState;
        public FurnaceHostProbe Probe;
        public OriginalFurnaceOracle.Player OriginalPlayer;
    }
    private static Host Create(bool original, int mask, int? target) {
        var host = new Host { Root = new GameObject(original ? "Original furnace" : "Ported furnace"),
            Probe = new FurnaceHostProbe { Mask = mask, ParserGemLimited = (mask & 1) == 0 } };
        live.Add(host.Root); host.Root.SetActive(false);
        var groupRoot = new GameObject("Original tab group", typeof(RectTransform)); groupRoot.transform.SetParent(host.Root.transform);
        host.Group = groupRoot.AddComponent<WorldTabGroup>();
        host.Tabs = Enumerable.Range(0, 4).Select(index => {
            var go = new GameObject("Tab " + index, typeof(RectTransform)); go.transform.SetParent(groupRoot.transform);
            var tab = go.AddComponent<WorldTabItem>(); tab.SetGroup(host.Group); return tab;
        }).ToArray();
        Set(host.Group, "m_ResetTab", host.Tabs[Enumerable.Range(0, 4).First(index => (mask & (1 << index)) == 0)]);
        Type type = original ? typeof(OriginalFurnaceOracle.BagualuPanel) : typeof(BagualuPanel);
        host.Panel = host.Root.AddComponent(type);
        Require(host.Panel != null, "Unity imports the exact native host controller type: " + type.FullName);
        Type dataType = type.GetNestedType("TabData");
        var rows = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(dataType));
        for (int i = 0; i < 4; i++) {
            object row = Activator.CreateInstance(dataType); Set(row, "TabItem", host.Tabs[i]);
            Set(row, "TabType", Enum.ToObject(Field(dataType, "TabType").FieldType, i + 1)); rows.Add(row);
        }
        Set(host.Panel, "TabDatas", rows); Set(host.Panel, "myToggleGroup", host.Group); Set(host.Panel, "myGemMergeToggle", host.Tabs[2]);
        host.Achievement = new GameObject("Achievement gem tab"); host.Achievement.transform.SetParent(host.Root.transform);
        Set(host.Panel, "mAchievementGemMergerTabItem", host.Achievement);
        if (original) {
            var panel = (OriginalFurnaceOracle.BagualuPanel)host.Panel;
            host.State = panel.StateSwitcher = WorldStateSwitcher<OriginalFurnaceOracle.BagualuFunctionType>.FromBindings(host.Root, Array.Empty<IWorldStateConfig>());
            host.OriginalPlayer = new OriginalFurnaceOracle.Player { Probe = host.Probe };
            OriginalFurnaceOracle.MeManager.MainPlayer = host.OriginalPlayer;
            OriginalFurnaceOracle.MeManager.Instance = new OriginalFurnaceOracle.Manager { OnPlayerUpdate = host.Probe.PlayerUpdated };
            if (target.HasValue) panel.Init((OriginalFurnaceOracle.BagualuFunctionType)target.Value);
        } else {
            var panel = (BagualuPanel)host.Panel; panel.Configure(host.Probe);
            host.State = panel.StateSwitcher = WorldStateSwitcher<BagualuFunctionType>.FromBindings(host.Root, Array.Empty<IWorldStateConfig>());
            if (target.HasValue) panel.Init((BagualuFunctionType)target.Value);
        }
        host.GemState = WorldStateSwitcher<bool>.FromBindings(host.Root, Array.Empty<IWorldStateConfig>());
        Set(host.Panel, "mGemStateSwitcher", host.GemState);
        var cookingRoot = new GameObject("Inactive original cooking owner"); cookingRoot.SetActive(false); cookingRoot.transform.SetParent(host.Root.transform);
        var cooking = cookingRoot.AddComponent<Zjcs.Official.CookingUI.CookingPanel>();
        Set(cooking, "mDefaultRecoveryItem", cookingRoot.transform); Set(host.Panel, "mCookingPanel", cooking);
        Require((Transform)host.Panel.GetType().GetMethod("GetDefaultRecoveryItem").Invoke(host.Panel, null) == cookingRoot.transform,
            "Host returns the original cooking page recovery anchor.");
        return host;
    }
    private static int State(object state) => Convert.ToInt32(state.GetType().GetProperty("State").GetValue(state));
    private static void Compare(Host actual, Host expected, string context) {
        Require(actual.Probe.Trace.SequenceEqual(expected.Probe.Trace), "Original qualification query ordering: " + context);
        for (int index = 0; index < 4; index++) {
            Require(actual.Tabs[index].gameObject.activeSelf == expected.Tabs[index].gameObject.activeSelf,
                "Original tab visibility: " + context + "/" + index);
            Require(actual.Group.GetAllTabs().Contains(actual.Tabs[index]) == expected.Group.GetAllTabs().Contains(expected.Tabs[index]),
                "Original registered tab membership: " + context + "/" + index);
            Require(actual.Tabs[index].isOn == expected.Tabs[index].isOn, "Original selected tab: " + context + "/" + index);
        }
        Require(State(actual.State) == State(expected.State) && State(actual.GemState) == State(expected.GemState), "Original state-switch dispatch: " + context);
        Require(actual.Achievement.activeSelf == expected.Achievement.activeSelf, "Original independent parser gate: " + context);
        Require((bool)Get(actual.Panel, "_Inited") == (bool)Get(expected.Panel, "_Inited"), "Shared original player initialization: " + context);
        Require(ListenerCount(actual) == ListenerCount(expected), "Original player subscription ownership: " + context);
    }
    private static int ListenerCount(Host host) => ((HashSet<Action>)Get(host.Probe.PlayerUpdated, "mActionSet")).Count;
    private static IEnumerator RunChecks() {
        checks = 0;
        var events = new GameObject("Process-local tab events", typeof(EventSystem)); live.Add(events);
        for (int mask = 0; mask < 15; mask++) {
            var targets = new List<int?> { null };
            targets.AddRange(Enumerable.Range(0, 4).Where(index => (mask & (1 << index)) == 0).Select(index => (int?)(index + 1)));
            foreach (var target in targets) {
                var actual = Create(false, mask, target); var expected = Create(true, mask, target);
                actual.Root.SetActive(true); expected.Root.SetActive(true); yield return null; yield return null;
                string context = mask + "/" + target;
                Compare(actual, expected, "open " + context);
                bool rejected = false;
                try { ((BagualuPanel)actual.Panel).Configure(actual.Probe); }
                catch (InvalidOperationException) { rejected = true; }
                Require(rejected, "Active native host rejects late role injection.");
                foreach (int index in Enumerable.Range(0, 4).Where(index => (mask & (1 << index)) == 0)) {
                    var pointer = new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left };
                    actual.Tabs[index].OnPointerClick(pointer); expected.Tabs[index].OnPointerClick(pointer);
                    Compare(actual, expected, "click " + context + "/" + index);
                }
                foreach (bool hasGem in new[] { false, true }) {
                    actual.Probe.HasGem = expected.Probe.HasGem = hasGem;
                    Invoke(actual.Panel, "RefreshGemMergeToggle"); Invoke(expected.Panel, "RefreshGemMergeToggle");
                    Compare(actual, expected, "gem query " + context + "/" + hasGem);
                }
                actual.Root.SetActive(false); expected.Root.SetActive(false);
                int oldState = State(actual.State);
                actual.Group.OnTabItemChanged.Invoke(actual.Tabs[0], true); expected.Group.OnTabItemChanged.Invoke(expected.Tabs[0], true);
                Require(State(actual.State) == oldState, "Disabled host releases its tab listener.");
                Compare(actual, expected, "disabled " + context);
                actual.Root.SetActive(true); expected.Root.SetActive(true);
                actual.Probe.PlayerUpdated.Invoke(); expected.Probe.PlayerUpdated.Invoke();
                Compare(actual, expected, "reopen and role refresh " + context);
                actual.Probe.Available = expected.Probe.Available = false; OriginalFurnaceOracle.MeManager.MainPlayer = null;
                actual.Probe.PlayerUpdated.Invoke(); expected.Probe.PlayerUpdated.Invoke();
                Compare(actual, expected, "role removed " + context);
                actual.Probe.Available = expected.Probe.Available = true; OriginalFurnaceOracle.MeManager.MainPlayer = expected.OriginalPlayer;
                actual.Probe.PlayerUpdated.Invoke(); expected.Probe.PlayerUpdated.Invoke();
                Compare(actual, expected, "role restored " + context);
                Object.Destroy(actual.Root); Object.Destroy(expected.Root); yield return null;
                Require(ListenerCount(actual) == 0 && ListenerCount(expected) == 0, "Destroyed hosts release their shared player listeners.");
                actual.Probe.Trace.Clear(); expected.Probe.Trace.Clear(); actual.Probe.PlayerUpdated.Invoke(); expected.Probe.PlayerUpdated.Invoke();
                Require(actual.Probe.Trace.Count == 0 && expected.Probe.Trace.Count == 0, "Released hosts never query a later role update.");
            }
        }
    }
}
