using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Official.StoryMasks;
using Zjcs.Official.WindowOperations;

public static class CurrentWindowQueueChecks
{
    static bool expectingFactoryFailure, observedFactoryFailure;
    public static bool ConsumeExpectedDiagnostic(string message)
    {
        if (expectingFactoryFailure && message.StartsWith("OpenWindow Exception, path:Original/SourceFactoryFailure\nSystem.InvalidOperationException: Isolated expected factory failure", StringComparison.Ordinal))
        { expectingFactoryFailure = false; observedFactoryFailure = true; return true; }
        return false;
    }
    [Serializable] sealed class ExpectedSettings { public string[] mWindowQueuePrioritySettings; }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static PopupWindowOperation Operation(string name, IWindowQueuePriorityProvider provider, WindowLifeType type = WindowLifeType.Local) =>
        new PopupWindowOperation("Original/" + name, null, false, type, null, false, provider);

    // Controlled factory boundary; it owns real Unity identities and delays at
    // the same cancellable UniTask.Yield boundary used by native preparation.
    sealed class Container : IStoryWindowContainer, IDisposable
    {
        public GameObject Root = new GameObject("Isolated source window container");
        public UnityEngine.Object Identity => Root;
        public int ContainerPriority { get; set; }
        public WindowContainerType ContainerType { get; set; }
        public bool Panel, Prepared, Throw;
        public readonly List<GameObject> Windows = new List<GameObject>();
        public bool HasWindowType(int type) => type == 1 && Panel;
        public async UniTask OpenWindow(PopupWindowOperation operation, CancellationToken token)
        {
            while (!Prepared) await UniTask.Yield(token, false);
            if (Throw) throw new InvalidOperationException("Isolated expected factory failure");
            operation.GameObject = new GameObject(operation.WindowName);
            Windows.Add(operation.GameObject); Panel = true;
        }
        public void Dispose()
        {
            foreach (var window in Windows) UnityEngine.Object.Destroy(window);
            UnityEngine.Object.Destroy(Root);
        }
    }

    public static async UniTask Verify(StoryMaskManager masks, CancellationToken token)
    {
        var settings = Resources.Load<WindowQueuePrioritySettings>("Window/WindowQueuePrioritySettings");
        var original = Resources.Load<TextAsset>("WindowQueueValidation/source-settings");
        Require(settings && original, "Current original window priority settings are staged");
        var expected = JsonUtility.FromJson<ExpectedSettings>(original.text).mWindowQueuePrioritySettings;
        var provider = new WindowQueuePriorityProvider { Settings = settings };
        for (int i = 0; i < expected.Length; i++)
            Require(provider.GetPrioritySetting(expected[i])?.Priority == i, "Native configuration preserves original priority order");
        Require(provider.GetPrioritySetting("UnlistedFixtureWindow") == null, "An unlisted window has no queue priority");
        var global = Operation("UnlistedFixtureWindow", provider, WindowLifeType.Global);
        Require(global.LifeType == WindowLifeType.Global && !global.IsQueue && global.keepWaiting,
            "Original operation constructor retains lifetime and pending state");

        var ordinaryA = Operation("OrdinaryA", provider); var ordinaryB = Operation("OrdinaryB", provider);
        var queuedFirst = Operation(expected[0], provider); var queuedLast = Operation(expected.Last(), provider);
        var owner = new GameObject("Queued source window identity"); queuedFirst.GameObject = owner;
        var queue = new WindowPopupQueue();
        queue.Push(ordinaryA); queue.Push(queuedLast); queue.Push(ordinaryB); queue.Push(queuedFirst);
        Require(queue.Pop() == queuedFirst, "Earlier configured priority wins among windows queued in the same frame");
        queue.TrySetCurrentQueueOp(queuedFirst);
        Require(queue.Pop() == ordinaryA && queue.Pop() == ordinaryB && queue.Pop() == null,
            "The current queued window blocks another queued window while ordinary windows retain FIFO access");
        var unrelated = new GameObject("Unrelated close");
        queue.OnWindowClosed(unrelated);
        Require(queue.Pop() == null, "Closing a different Unity identity does not release the queued window");
        queue.OnWindowClosed(owner);
        Require(queue.Pop() == queuedLast, "The matching close releases the next queued window");
        queue.TrySetCurrentQueueOp(queuedLast); queuedLast.GameObject = owner;
        UnityEngine.Object.DestroyImmediate(owner);
        var afterDestroyed = Operation(expected[0], provider); queue.Push(afterDestroyed);
        Require(queue.Pop() == afterDestroyed, "Destroyed Unity identities release the queued-window lock");

        var older = Operation(expected.Last(), provider);
        await UniTask.NextFrame(token);
        var newer = Operation(expected[0], provider);
        queue.Push(newer); queue.Push(older);
        Require(queue.Pop() == older && queue.Pop() == newer, "Original frame ordering precedes configured priority");
        var removed = Operation(expected[0], provider); var kept = Operation("Kept", provider);
        queue.Push(removed); queue.Push(kept); queue.Remove(removed.WindowName);
        Require(!removed.IsDone && queue.Pop() == kept && queue.Pop() == null,
            "Removing a pending operation preserves the original lack of completion callbacks");
        var cancelA = Operation("CancelOrdinary", provider); var cancelB = Operation(expected[0], provider);
        var cancelCurrent = Operation(expected.Last(), provider);
        queue.Push(cancelA); queue.Push(cancelB); queue.TrySetCurrentQueueOp(cancelCurrent);
        int cancelled = 0;
        foreach (var operation in new[] { cancelA, cancelB, cancelCurrent })
            operation.OnAfterDoneComplete += result => { Require(result == PopupWindowOperationResult.Cacnel, "Clear preserves the original cancel result"); cancelled++; };
        queue.Clear();
        Require(cancelled == 3 && queue.OpList.Count == 0 && queue.QueueOps.Count == 0, "Clear completes both queues and their current queued operation");

        using var container = new Container();
        using var pump = new StoryWindowOperationPump();
        pump.AddContainer(container);
        var preparation = Operation("SourcePreparation", provider);
        var order = new List<string>();
        pump.OnOpeningWindowStateChanged += opening => order.Add(opening ? "opening" : "closed-opening");
        preparation.OnComplete += _ => { Require(pump.OpeningWindow, "Operation callbacks run before the manager clears its current operation"); order.Add("complete"); };
        preparation.OnAfterDoneComplete += _ => order.Add("after");
        pump.EnqueuePreparedOperation(preparation);
        Require(pump.IsPopingUp && !pump.OpeningWindow, "A regular pending operation blocks the graph before factory preparation starts");
        var wait = StoryWindowWait.Wait(() => pump, masks, token);
        while (!pump.OpeningWindow) await UniTask.NextFrame(token);
        await UniTask.NextFrame(token);
        Require(!wait.Status.IsCompleted() && masks.EnableInvisibleMask, "The actual pump's pending factory drives the native story mask");
        container.Prepared = true;
        while (!preparation.IsDone || pump.OpeningWindow) await UniTask.NextFrame(token);
        await UniTask.NextFrame(token);
        Require(order.SequenceEqual(new[] { "opening", "complete", "after", "closed-opening" }), "Original completion and opening-state notification order is preserved");
        Require(pump.HasWindowType(1) && !wait.Status.IsCompleted() && !masks.EnableInvisibleMask,
            "Container membership keeps the graph waiting after factory completion restores input");
        container.Panel = false;
        await wait;

        container.Prepared = false;
        var stopping = Operation("CancelledPreparation", provider);
        int stopped = 0;
        stopping.OnAfterDoneComplete += result => { Require(result == PopupWindowOperationResult.Cacnel, "Removing a container cancels its opening operation"); stopped++; };
        pump.EnqueuePreparedOperation(stopping);
        while (!pump.OpeningWindow) await UniTask.NextFrame(token);
        pump.RemoveContainer(container);
        while (!stopping.IsDone || pump.OpeningWindow) await UniTask.NextFrame(token);
        Require(stopped == 1, "Cancelled preparation completes once");
        var absent = Operation("NoGlobalContainer", provider, WindowLifeType.Global);
        int absentCancelled = 0;
        absent.OnAfterDoneComplete += result => { Require(result == PopupWindowOperationResult.Cacnel, "Missing original container yields cancel"); absentCancelled++; };
        pump.EnqueuePreparedOperation(absent);
        while (!absent.IsDone) await UniTask.NextFrame(token);
        Require(absentCancelled == 1 && !pump.OpeningWindow, "An operation with no target container never enters opening state");

        // QueueOps alone are intentionally absent from IsPopingUp. Hold one
        // queued Unity window so another queued operation remains pending.
        pump.AddContainer(container); container.Prepared = true;
        var shown = Operation(expected[0], provider); pump.EnqueuePreparedOperation(shown);
        while (!shown.IsDone || pump.OpeningWindow) await UniTask.NextFrame(token);
        container.Panel = false;
        var pendingQueued = Operation(expected.Last(), provider); pump.EnqueuePreparedOperation(pendingQueued);
        Require(pump.HasQueueOp && !pump.IsPopingUp && StoryWindowWait.IsAllNoTipWinClosed(pump),
            "A queued notification waiting behind another window does not become a regular pending operation");
        await UniTask.NextFrame(token);
        Require(!pendingQueued.IsDone, "The current queued identity holds the notification queue");
        pump.OnWindowClosed.SafeInvoke(shown.GameObject);
        while (!pendingQueued.IsDone || pump.OpeningWindow) await UniTask.NextFrame(token);
        var failed = Operation("SourceFactoryFailure", provider);
        int failedSuccess = 0, failedResult = 0;
        failed.OnComplete += _ => failedSuccess++;
        failed.OnAfterDoneComplete += result => { Require(result == PopupWindowOperationResult.Fail, "Factory errors retain the original failure result"); failedResult++; };
        expectingFactoryFailure = true; observedFactoryFailure = false; container.Throw = true;
        try
        {
            pump.EnqueuePreparedOperation(failed);
            while (!failed.IsDone || pump.OpeningWindow) await UniTask.NextFrame(token);
            Require(observedFactoryFailure && failedSuccess == 0 && failedResult == 1,
                "A factory exception logs once, skips success callbacks and completes with Fail");
        }
        finally { expectingFactoryFailure = false; container.Throw = false; }
        UnityEngine.Object.Destroy(unrelated);
        Debug.Log("CURRENT_WINDOW_QUEUE_AND_PUMP_PASSED");
    }
}
