using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.WindowOperations;
using Zjcs.Official.World.Map13MiniMapWindows;
using WindowLifeType = Zjcs.Official.WindowOperations.WindowLifeType;

public static class CurrentWindowManagerChecks
{
    static bool expectedFailure, observedFailure;
    public static bool ConsumeExpectedDiagnostic(string message)
    {
        if (expectedFailure && message.StartsWith("OpenWindow Exception, path:Original/SourceFactoryFailure\nSystem.InvalidOperationException: Isolated native factory failure", StringComparison.Ordinal))
        { expectedFailure = false; observedFailure = true; return true; }
        return false;
    }
    sealed class Lease : IWindowAssetOperation
    {
        public GameObject Result { get; set; }
        public bool Block;
        public object Current => null;
        public bool MoveNext() => Block;
        public void Reset() { }
        public void Release(bool unload) { }
    }
    sealed class Host : IWindowFactoryHost, IWindowContainerApplication
    {
        public WindowManager Manager;
        public readonly Dictionary<string, GameObject> Prefabs = new Dictionary<string, GameObject>();
        public readonly HashSet<string> Blocked = new HashSet<string>();
        public GAction OnLowMemory { get; } = new GAction();
        public IWindowAssetOperation LoadAssetAsync(string path)
        {
            if (path == "UI/Original/SourceFactoryFailure.prefab") throw new InvalidOperationException("Isolated native factory failure");
            Require(Prefabs.ContainsKey(path), "Unexpected original window asset path: " + path);
            return new Lease { Result = Prefabs[path], Block = Blocked.Contains(path) };
        }
        public GameObject InstantiateInactive(GameObject prefab, Transform parent, bool worldPositionStays) =>
            UnityEngine.Object.Instantiate(prefab, parent, worldPositionStays);
        public void InjectGameObject(GameObject instance) => instance.GetComponent<PopupWindow>().WindowManager = Manager;
    }
    sealed class WindowOperator : IWindowOperator { public GameObject Operator { get; set; } }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static void Set(object owner, string name, object value) => owner.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance).SetValue(owner, value);
    static PopupWindow Template(Host host, string name, WindowType type, AnimationClip clip, bool full = false)
    {
        var go = new GameObject("Original " + name, typeof(RectTransform)); go.SetActive(false);
        var window = go.AddComponent<PopupWindow>(); Set(window, "mWindowType", type); Set(window, "mFullScreen", full);
        Set(window, "mShowClip", clip); window.SetHideAnimClip(clip);
        host.Prefabs.Add("UI/Original/" + name + ".prefab", go); return window;
    }
    static WindowContainer Container(string name, int priority, WindowContainerType type, Host host, PopupWindowsFactory factory)
    {
        var go = new GameObject(name, typeof(RectTransform), typeof(Canvas)); go.SetActive(false);
        var container = go.AddComponent<WindowContainer>(); container.ContainerPriority = priority;
        Set(container, "mContainerType", type); Set(container, "MaskList", new List<WindowMaskBase>());
        container.ApplicationService = host; container.WindowManager = host.Manager; container.PopupWindowsFactory = factory;
        go.SetActive(true); return container;
    }
    static PopupWindowOperation Op(WindowManager manager, string name, WindowLifeType life = WindowLifeType.Local,
        string node = null, bool context = false, Action<GameObject> initialize = null) =>
        new PopupWindowOperation("Original/" + name, initialize, false, life, node, context, manager.WindowQueuePriorityProvider);
    static async UniTask Done(WindowManager manager, PopupWindowOperation op, CancellationToken token) =>
        await UniTask.WaitUntil(() => op.IsDone && !manager.OpeningWindow, cancellationToken: token);

    public static async UniTask Verify(CancellationToken token)
    {
        using var manager = new WindowManager();
        bool singletonRejected = false; try { new WindowManager(); } catch (Exception) { singletonRejected = true; }
        Require(singletonRejected && WindowManager.Instance == manager, "Original singleton identity is retained");
        var state = new NativeStoryWindowState(manager); var host = new Host { Manager = manager };
        var maskHost = new GameObject("Actual native story mask host").AddComponent<Zjcs.Presentation.World.NativeStoryMaskHost>();
        maskHost.BindNativeWindows(state);
        var maskOpening = new List<bool>(); int maskClosing = 0, maskClosed = 0;
        maskHost.OnOpeningWindowStateChanged += value => maskOpening.Add(value);
        maskHost.OnWindowClosing += _ => maskClosing++;
        maskHost.OnWindowClosed += _ => maskClosed++;
        using var factory = new PopupWindowsFactory(host);
        var clip = new AnimationClip(); clip.SetCurve("", typeof(Transform), "m_LocalPosition.x", AnimationCurve.Linear(0, 0, .25f, 0));
        foreach (string name in new[] { "GlobalPanel", "LocalPanel", "InheritedPanel", "AwaitClose", "AwardPanel", "LevelUpNotify", "Cancel" })
            Template(host, name, WindowType.Panel, clip);
        Template(host, "FullPanel", WindowType.Panel, clip, true); Template(host, "Tip", WindowType.Tip, null);
        var local = Container("Actual local container", 5, WindowContainerType.Local, host, factory);
        var laterLocal = Container("Later local container", 20, WindowContainerType.Local, host, factory);
        var global = Container("Actual global container", 0, WindowContainerType.Global, host, factory);
        Require(manager.GetContainer(WindowLifeType.Local) == local && manager.GetContainer(WindowLifeType.PassiveGlobal) == global,
            "Original lifetime routing selects the first matching priority-sorted native container");
        var transitions = new List<string>();
        using var opening = manager.OnOpeningWindowStateChanged.Subscribe(value => transitions.Add(value ? "opening" : "idle"));
        var globalOp = Op(manager, "GlobalPanel", WindowLifeType.Global, "OriginalGlobalNode");
        globalOp.OnComplete += _ => transitions.Add(manager.OpeningWindow ? "complete-during-open" : "wrong-completion");
        manager.Popup(null, globalOp);
        Require(state.IsPopingUp && !state.OpeningWindow, "Pending regular operations block before the manager begins native opening");
        await Done(manager, globalOp, token);
        var globalWindow = globalOp.PopupWindow;
        Require(globalWindow.State == PopupWindow.EState.Showing && transitions.SequenceEqual(new[] { "opening", "complete-during-open", "idle" }),
            "Actual operation callbacks precede opening=false and completion precedes the show animation");
        Require(maskOpening.SequenceEqual(new[] { true, false }), "The actual story mask host forwards operation events even while show animation is still running");
        var localOp = Op(manager, "LocalPanel"); manager.Popup(null, localOp); await Done(manager, localOp, token);
        Require(manager.Windows.First() == localOp.PopupWindow && manager.Windows.Last() == globalWindow,
            "Original window list places local windows before existing global windows");
        var button = new GameObject("Actual window operator"); button.transform.SetParent(globalWindow.transform, false);
        var inherited = Op(manager, "InheritedPanel"); manager.Popup(new WindowOperator { Operator = button }, inherited);
        Require(inherited.LifeType == WindowLifeType.PassiveGlobal && inherited.WindowNode == "OriginalGlobalNode",
            "Native operator context inherits the original global lifetime and window node before enqueue");
        await Done(manager, inherited, token);
        Require(inherited.GameObject.transform.parent == global.transform && state.LastNonTipWindow == inherited.GameObject,
            "The story adapter reads actual original container ordering and window identity");
        Require(maskHost.LastNonTipWindow == inherited.GameObject && maskClosing == 0 && maskClosed == 0,
            "Native mask target changes do not invent close events for underlying windows");
        var full = Op(manager, "FullPanel", WindowLifeType.Global); manager.Popup(null, full); await Done(manager, full, token);
        var overrideRoot = new GameObject("Original full-screen override"); overrideRoot.SetActive(false);
        overrideRoot.transform.SetParent(full.GameObject.transform, false); var screenOverride = overrideRoot.AddComponent<PopupWindowFullScreenOverride>();
        Set(screenOverride, "mFullScreen", false); overrideRoot.SetActive(true);
        await UniTask.WaitUntil(() => full.PopupWindow.State == PopupWindow.EState.Show, cancellationToken: token);
        Require(manager.Windows.All(window => !window.IsPause), "A show-time override defers to final full-screen state at opened notification");
        overrideRoot.SetActive(false);
        Require(localOp.PopupWindow.IsPause && globalWindow.IsPause && inherited.PopupWindow.IsPause,
            "A visible full-screen change pauses the actual earlier native windows");
        manager.Close(full.GameObject);
        Require(full.PopupWindow.State == PopupWindow.EState.Hiding && manager.Windows.All(window => !window.IsPause),
            "Original removal-before-hiding resumes the preceding windows immediately");
        Require(maskClosing == 1 && maskClosed == 0 && maskHost.LastNonTipWindow == inherited.GameObject,
            "The actual mask host forwards closing separately from closed and queries membership after removal");
        manager.CloseAll(true); await UniTask.NextFrame(token);
        var tip = Op(manager, "Tip"); manager.Popup(null, tip); await Done(manager, tip, token);
        Require(StoryWindowWait.IsAllNoTipWinClosed(state) && state.LastNonTipWindow == null,
            "The actual native tip is ignored by the original non-tip wait and mask target lookup");
        var awaited = Op(manager, "AwaitClose"); manager.Popup(null, awaited); await Done(manager, awaited, token);
        await UniTask.WaitUntil(() => awaited.PopupWindow.State == PopupWindow.EState.Show, cancellationToken: token);
        int met = 0; var condition = new AllNoTipWinClosedCondition(() => state); condition.OnMet += _ => met++; condition.OnStart();
        Require(met == 0, "Original condition subscribes while a native panel is present");
        manager.Close(awaited.GameObject);
        Require(StoryWindowWait.IsAllNoTipWinClosed(state) && met == 0 && awaited.PopupWindow.State == PopupWindow.EState.Hiding,
            "Native list removal satisfies polling while the subscribed condition still waits for original closed notification");
        await UniTask.WaitUntil(() => met == 1, cancellationToken: token); condition.OnEnd();
        manager.CloseAll(true);
        var settings = Resources.Load<WindowQueuePrioritySettings>("Window/WindowQueuePrioritySettings");
        Require(settings && settings.TryGetWindowPrioritySetting("AwardPanel", out _), "Original queued-window configuration is staged");
        manager.WindowQueuePriorityProvider = new WindowQueuePriorityProvider { Settings = settings };
        var queuedA = Op(manager, "AwardPanel"); var queuedB = Op(manager, "LevelUpNotify");
        manager.Popup(null, queuedA); manager.Popup(null, queuedB);
        Require(!state.IsPopingUp && manager.HasQueueOp && StoryWindowWait.IsAllNoTipWinClosed(state),
            "The native manager preserves the source distinction between priority-only queues and pending regular operations");
        await UniTask.WaitUntil(() => queuedA.IsDone || queuedB.IsDone, cancellationToken: token);
        var first = queuedA.IsDone ? queuedA : queuedB; var second = queuedA.IsDone ? queuedB : queuedA;
        Require(!second.IsDone, "The first actual native queued window locks the next queued operation");
        await UniTask.WaitUntil(() => first.PopupWindow.State == PopupWindow.EState.Show, cancellationToken: token);
        manager.Close(first.GameObject);
        Require(!second.IsDone && first.PopupWindow.State == PopupWindow.EState.Hiding,
            "Priority queue ownership persists through the original hide animation");
        await Done(manager, second, token); manager.CloseAll(true);
        host.Blocked.Add("UI/Original/Cancel.prefab"); var cancel = Op(manager, "Cancel"); int cancelled = 0;
        cancel.OnAfterDoneComplete += result => { Require(result == PopupWindowOperationResult.Cacnel, "Original native cancellation result"); cancelled++; };
        manager.Popup(null, cancel); await UniTask.WaitUntil(() => manager.OpeningWindow, cancellationToken: token);
        local.gameObject.SetActive(false); await Done(manager, cancel, token);
        Require(cancelled == 1 && !cancel.GameObject, "Disabling the native target container cancels its actual resource preparation once");
        local.gameObject.SetActive(true);
        expectedFailure = true; var failure = Op(manager, "SourceFactoryFailure"); int failed = 0;
        failure.OnAfterDoneComplete += result => { Require(result == PopupWindowOperationResult.Fail, "Native factory failure result"); failed++; };
        manager.Popup(null, failure); await Done(manager, failure, token);
        Require(observedFailure && !expectedFailure && failed == 1, "Native factory errors are diagnosed and finish their operation once");
        var recovery = Op(manager, "Tip"); manager.Popup(null, recovery); await Done(manager, recovery, token);
        UnityEngine.Object.Destroy(maskHost.gameObject); await UniTask.NextFrame(token);
        int closedBeforeUnbound = maskClosed;
        manager.CloseAll(true);
        Require(maskClosed == closedBeforeUnbound, "Destroyed mask hosts unsubscribe from actual native window events");
        UnityEngine.Object.Destroy(local.gameObject); UnityEngine.Object.Destroy(laterLocal.gameObject); UnityEngine.Object.Destroy(global.gameObject);
        foreach (var prefab in host.Prefabs.Values) UnityEngine.Object.Destroy(prefab);
        UnityEngine.Object.Destroy(clip); await UniTask.NextFrame(token);
        Debug.Log("CURRENT_WINDOW_MANAGER_AND_STORY_STATE_NATIVE_PASSED");
    }
}
