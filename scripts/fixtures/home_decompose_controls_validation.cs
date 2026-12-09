using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.HomeDecomposeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Validation.HomeCommon;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class HomeDecomposeControlsValidation
{
    const string Active = "Zjcs.HomeDecompose.Controls.Active";
    static int checks;
    static readonly HashSet<string> coverage = new HashSet<string>();
    static readonly List<GameObject> live = new List<GameObject>();
    static HomeDecomposeControlsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active, false)) return;
            HomeValidationRuntime.Begin(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), Active, "result.json",
                "HOME_DECOMPOSE_CONTROLS_PASSED", RunChecks, () => checks, () => {
                    foreach (var root in live) if (root) Object.DestroyImmediate(root); live.Clear();
                });
        };
    }
    public static void Run()
    { EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode(); }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); checks++; }
    static FieldInfo Field(Type type, string name)
    {
        for (; type != null; type = type.BaseType) {
            var value = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
            if (value != null) return value;
        }
        throw new MissingFieldException(name);
    }
    static object Get(object owner, string name) => Field(owner.GetType(), name).GetValue(owner);
    static void Set(object owner, string name, object value) => Field(owner.GetType(), name).SetValue(owner, value);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethod(name,
        BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).Invoke(owner, args);
    static WorldMultiLanguageText Label(Transform parent)
    {
        var root = new GameObject("text input", typeof(RectTransform), typeof(TextMeshProUGUI)); root.transform.SetParent(parent, false);
        root.SetActive(false); var text = root.AddComponent<WorldMultiLanguageText>(); text.Localizer = key => key; return text;
    }
    sealed class Host
    {
        public GameObject Root;
        public Component Panel, Preview;
        public readonly List<Component> Quick = new List<Component>();
        public DecomposeProbe Probe;
        public Toggle Retain;
        public Button Submit;
        public WorldMultiLanguageText Count;
    }
    static Host Create(bool original, int count, int mask)
    {
        var host = new Host { Root = new GameObject("Explicit decompose controller inputs"), Probe = DecomposeProbe.Create(count, mask) };
        live.Add(host.Root); host.Root.SetActive(false); if (original) OriginalHomeDecompose.Oracle.Services = host.Probe;
        Type TypeOf(string name) => original ? typeof(OriginalHomeDecompose.DecomposePanel).Assembly.GetType("OriginalHomeDecompose." + name, true)
            : typeof(DecomposePanel).Assembly.GetType("Zjcs.Official.HomeDecomposeUI." + name, true);
        host.Panel = host.Root.AddComponent(TypeOf("DecomposePanel"));
        if (!original) ((DecomposePanel)host.Panel).Configure(host.Probe);
        var previewRoot = new GameObject("preview controller input"); previewRoot.transform.SetParent(host.Root.transform, false);
        host.Preview = previewRoot.AddComponent(TypeOf("DecomposePreviewContent"));
        if (!original) ((DecomposePreviewContent)host.Preview).Configure(host.Probe);
        Set(host.Preview, "mShowSwitcher", WorldStateSwitcher<bool>.FromBindings(previewRoot, Array.Empty<IWorldStateConfig>()));
        Set(host.Preview, "mController", new List<GameObject>()); Set(host.Panel, "mPreviewContent", host.Preview);
        Type quickType = TypeOf("EquipSplitPanelDetailPanelQuickSelectItem"), selectionType = TypeOf("EquipSplitPanelSelectedType");
        var quickList = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(quickType));
        for (int quality = 1; quality <= 10; quality++) {
            var root = new GameObject("quick input " + quality); root.transform.SetParent(host.Root.transform, false);
            var quick = root.AddComponent(quickType); var button = root.AddComponent<Button>();
            Set(quick, "Btn", button); Set(quick, "QualityText", Label(root.transform));
            Set(quick, "QuickSelectSplitType", Enum.ToObject(quickType.GetNestedType("SplitType"), quality));
            var stateType = typeof(WorldStateSwitcher<>).MakeGenericType(selectionType);
            Set(quick, "mStateSwitcher", stateType.GetMethod("FromBindings").Invoke(null, new object[] { root, Array.Empty<IWorldStateConfig>() }));
            host.Quick.Add(quick); quickList.Add(quick);
        }
        Set(host.Panel, "QuickSelecteItems", quickList);
        var scroll = new GameObject("scroll output boundary", typeof(RectTransform)); scroll.transform.SetParent(host.Root.transform, false); scroll.SetActive(false);
        var scrollControl = scroll.AddComponent<DecomposeScrollProbe>();
        var content = new GameObject("empty scroll content input", typeof(RectTransform)); content.transform.SetParent(scroll.transform, false);
        Set(scrollControl, "m_Content", content.GetComponent<RectTransform>());
        Set(host.Panel, "myScrollRect", scrollControl);
        var retain = new GameObject("retain better input"); retain.transform.SetParent(host.Root.transform, false); host.Retain = retain.AddComponent<Toggle>();
        var submit = new GameObject("submit input"); submit.transform.SetParent(host.Root.transform, false); host.Submit = submit.AddComponent<Button>();
        host.Count = Label(host.Root.transform); Set(host.Panel, "myNumTxt", host.Count);
        Set(host.Panel, "RetainBetterEquipToggle", host.Retain); Set(host.Panel, "myDecomposeBtn", host.Submit);
        var empty = new GameObject("empty output"); empty.transform.SetParent(host.Root.transform, false); Set(host.Panel, "EmptyTipGo", empty);
        host.Root.SetActive(true); return host;
    }
    static void Click(Button button)
    {
        ExecuteEvents.Execute(button.gameObject, new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left }, ExecuteEvents.pointerClickHandler);
    }
    static string Snapshot(Host host)
    {
        var selected = (Dictionary<ulong, long>)Get(host.Panel, "SelectedItems");
        if (selected.Count == 99) coverage.Add("99 selected");
        foreach (var key in new[] { "ui_once_decompose_batch_limit_key", "ui_text_treasure_split_count_tip", "EquipSplitPanel.materials_empty", "confirm:ui_decomposepanel_equip_piece_tip" })
            if (host.Probe.Messages.Any(message => message.StartsWith(key, StringComparison.Ordinal))) coverage.Add(key);
        if (host.Probe.Trace.Contains("invalid:1004")) coverage.Add("invalid selection filtered");
        var map = (IDictionary)Get(host.Preview, "mItemToAmount");
        string preview = string.Join(",", map.Keys.Cast<object>().Select(key => key.GetType().GetProperty("ClassId").GetValue(key) + "=" + map[key]));
        return string.Join("|", string.Join(",", selected.Select(pair => pair.Key + "=" + pair.Value)),
            string.Join(",", ((IEnumerable)Get(host.Panel, "SplitItemList")).Cast<HomeDecomposeItemData>().Select(item => item.ItemIndex)),
            string.Join(",", host.Quick.Select(quick => quick.gameObject.activeSelf + ":" + Convert.ToInt32(quick.GetType().GetProperty("CurrentType").GetValue(quick)))),
            preview, string.Join(";", host.Probe.Messages), string.Join(";", host.Probe.Requests), host.Probe.Subscribers, host.Probe.Conditions,
            string.Join(";", host.Probe.Trace));
    }
    static List<string> Scenario(bool original, int count, int mask)
    {
        var host = Create(original, count, mask); var states = new List<string> { Snapshot(host) };
        foreach (var quick in host.Quick) {
            if (quick.gameObject.activeInHierarchy) Click((Button)Get(quick, "Btn")); states.Add(Snapshot(host));
        }
        host.Retain.isOn = false; states.Add(Snapshot(host));
        foreach (var quick in host.Quick.Take(7)) if (quick.gameObject.activeInHierarchy) Click((Button)Get(quick, "Btn"));
        states.Add(Snapshot(host));
        if (count > 0) { host.Probe.Lock(1, true); states.Add(Snapshot(host)); host.Probe.Lock(1, false); host.Probe.Equip(1); states.Add(Snapshot(host)); }
        host.Probe.Status(1001); states.Add(Snapshot(host));
        host.Probe.TreasureValid = false; Click(host.Submit); states.Add(Snapshot(host)); host.Probe.TreasureValid = true;
        var selected = (Dictionary<ulong, long>)Get(host.Panel, "SelectedItems"); selected.Clear(); selected.Add(1004, 6);
        Click(host.Submit); states.Add(Snapshot(host));
        host.Probe.Inventory.RemoveAll(item => item.Index == 1004); host.Probe.Confirmation?.Invoke(); states.Add(Snapshot(host));
        while (host.Probe.Replies.Count > 0) host.Probe.Replies.Dequeue()(); states.Add(Snapshot(host));
        Click(host.Submit); states.Add(Snapshot(host));
        Object.DestroyImmediate(host.Root); Require(host.Probe.Subscribers == 0 && host.Probe.Conditions == 0, "Every original player/condition subscription is released.");
        return states;
    }
    static void CheckPreviewKeys()
    {
        var probe = DecomposeProbe.Create(0, 0);
        probe.Definitions[503] = new DecomposeProbe.Info { ClassId = 503, ItemType = ItemType.Sword, Quality = Quality.Orange };
        probe.Definitions[504] = new DecomposeProbe.Info { ClassId = 504, ItemType = ItemType.Sword, Quality = Quality.Orange };
        probe.Definitions[505] = new DecomposeProbe.Info { ClassId = 505, ItemType = ItemType.PetPiece, Quality = Quality.White };
        probe.Definitions[506] = new DecomposeProbe.Info { ClassId = 506, ItemType = ItemType.PetPiece, Quality = Quality.Red };
        OriginalHomeDecompose.Oracle.Services = probe;
        foreach (int left in new[] { 501, 502, 503, 504, 505, 506 }) foreach (int right in new[] { 501, 502, 503, 504, 505, 506 }) {
            var a = new DecomposePreviewContent.SortKey(left, probe); var b = new DecomposePreviewContent.SortKey(right, probe);
            var x = new OriginalHomeDecompose.DecomposePreviewContent.SortKey(left); var y = new OriginalHomeDecompose.DecomposePreviewContent.SortKey(right);
            Require(a.CompareTo(b) == x.CompareTo(y), "Original preview order retains type, descending quality and class-ID tie breaks.");
            Require(a.Equals(b) == x.Equals(y) && a.GetHashCode() == x.GetHashCode(), "Preview key equality/hash retains the original class identity.");
            Require((a == b) == (x == y) && (a != b) == (x != y) && (a < b) == (x < y)
                && (a <= b) == (x <= y) && (a > b) == (x > y) && (a >= b) == (x >= y), "Original preview key relational operators agree.");
        }
    }
    static IEnumerator RunChecks()
    {
        CheckPreviewKeys();
        var events = new GameObject("Process-local pointer event input").AddComponent<EventSystem>(); live.Add(events.gameObject);
        string Empty(bool original) {
            var host = Create(original, 0, 0); host.Probe.Inventory.Clear(); Call(host.Panel, "RefreshEquips", true);
            Require(((GameObject)Get(host.Panel, "EmptyTipGo")).activeSelf, "Empty inventory activates the original empty tip.");
            Require(((IList)Get(host.Panel, "SplitItemList")).Count == 0, "Empty inventory has no decompose candidates.");
            Click(host.Submit); string state = Snapshot(host); Object.DestroyImmediate(host.Root); return state;
        }
        Require(Empty(true) == Empty(false), "Compiled original empty-list, preview reset and empty-submit feedback agree.");
        foreach (int count in new[] { 0, 1, 98, 99, 100, 180 }) foreach (int mask in new[] { 0, 1, 2, 7, 64, 127 }) {
            var expected = Scenario(true, count, mask); var actual = Scenario(false, count, mask);
            Require(expected.Count == actual.Count, "Original scenario state count.");
            for (int index = 0; index < expected.Count; index++) Require(expected[index] == actual[index],
                "Compiled original decompose selection/preview/request/event trace differs at " + count + "/" + mask + "/" + index
                + "\nExpected: " + expected[index] + "\nActual: " + actual[index]);
            yield return null;
        }
        foreach (var required in new[] { "99 selected", "ui_once_decompose_batch_limit_key", "ui_text_treasure_split_count_tip", "EquipSplitPanel.materials_empty", "confirm:ui_decomposepanel_equip_piece_tip", "invalid selection filtered" })
            Require(coverage.Contains(required), "Original oracle actually exercises: " + required);
    }
}
