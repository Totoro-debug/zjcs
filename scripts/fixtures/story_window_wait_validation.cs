using System;
using System.IO;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Story;
using Zjcs.Presentation.World;
using Zjcs.Official.WorldUI;

[InitializeOnLoad]
public static class StoryWindowWaitValidation
{
    const string Active = "Zjcs.StoryWindowWaitValidation.Active";
    static StoryWindowWaitValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Isolated story window waits").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned island validation project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }

    sealed class Windows : IStoryWindowState
    {
        public bool Poping, Opening, Panel, Dialog, Tip;
        public bool IsPopingUp => Poping;
        public bool OpeningWindow => Opening;
        public bool HasWindowType(int type) => type == 1 ? Panel : type == 2 ? Dialog : type == 3 && Tip;
        Action<bool> openingChanged;
        Action<GameObject> closed;
        public int OpeningListeners, ClosedListeners;
        public event Action<bool> OnOpeningWindowStateChanged
        { add { openingChanged += value; OpeningListeners++; } remove { openingChanged -= value; OpeningListeners--; } }
        public event Action<GameObject> OnWindowClosed
        { add { closed += value; ClosedListeners++; } remove { closed -= value; ClosedListeners--; } }
        public void NotifyOpening(bool value) => openingChanged?.Invoke(value);
        public void NotifyClosed() => closed?.Invoke(null);
    }

    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        async void Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            Application.logMessageReceived += Observe;
            try
            {
                using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(20));
                await Check(deadline.Token);
                Require(failure == null, "Window wait logged an error: " + failure);
                Debug.Log("STORY_WINDOW_WAITS_NATIVE_PASSED");
                SessionState.SetBool(Active, false); EditorApplication.Exit(0);
            }
            catch (Exception error)
            { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); }
        }

        async UniTask Check(CancellationToken token)
        {
            var canvas = new GameObject("Native mask test canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
            canvas.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            var host = NativeStoryMaskHost.Create(canvas.transform);
            var masks = host.Manager;
            var windows = new Windows { Tip = true };
            masks.SetInvisibleMask(true);
            await StoryWindowWait.Wait(() => windows, masks, token);
            Require(masks.EnableInvisibleMask, "The immediate tip-only branch leaves existing masks untouched");
            masks.Reset();

            windows.Poping = true;
            var wait = StoryWindowWait.Wait(() => windows, masks, token);
            Require(!wait.Status.IsCompleted() && !masks.EnableInvisibleMask,
                "A pending open blocks the graph before a window exists, without blocking input until opening starts");
            windows.Opening = true;
            await UniTask.NextFrame(token);
            Require(!wait.Status.IsCompleted() && masks.EnableInvisibleMask, "An active open enables the actual native invisible mask");
            windows.Opening = windows.Poping = false; windows.Panel = true;
            await UniTask.NextFrame(token);
            Require(!wait.Status.IsCompleted() && !masks.EnableInvisibleMask, "A panel keeps the wait pending while input is restored");
            windows.Panel = false; windows.Dialog = true;
            await UniTask.NextFrame(token);
            Require(!wait.Status.IsCompleted(), "A dialog also blocks the graph");
            var closing = new GameObject("Actual closing dialog", typeof(RectTransform), typeof(Canvas), typeof(CanvasGroup), typeof(Animator))
                .AddComponent<WorldPopupWindow>();
            var hide = new AnimationClip();
            hide.SetCurve("", typeof(CanvasGroup), "m_Alpha", AnimationCurve.Linear(0, 1, 2, 0));
            closing.mHideClip = hide;
            closing.Hide(null);
            // Original WindowContainer.InternalClose removes the member before
            // awaiting Hide. An active closing GameObject must not override it.
            windows.Dialog = false;
            await wait;
            Require(!masks.EnableInvisibleMask, "Normal completion releases the native invisible mask");
            Require(closing.IsVisible && closing.State == WorldPopupWindow.EState.Hiding,
                "The run wait observes container removal while the actual hide animation is still running");

            using (var cancel = new CancellationTokenSource())
            {
                windows.Opening = windows.Poping = true;
                var cancelled = StoryWindowWait.Wait(() => windows, masks, cancel.Token);
                Require(masks.EnableInvisibleMask, "Opening applies the mask before the first yield");
                cancel.Cancel(); bool observed = false;
                try { await cancelled; } catch (OperationCanceledException) { observed = true; }
                Require(observed && !masks.EnableInvisibleMask, "Cancellation propagates and releases the actual native mask");
            }

            windows.Opening = windows.Poping = false;
            var condition = new AllNoTipWinClosedCondition(() => windows);
            int met = 0;
            condition.OnMet += _ => met++;
            condition.OnStart();
            Require(met == 1 && windows.OpeningListeners == 0 && windows.ClosedListeners == 0,
                "An already-met condition fires synchronously without subscribing");
            windows.Panel = true;
            condition.OnStart();
            Require(windows.OpeningListeners == 1 && windows.ClosedListeners == 1, "A blocked condition observes both original manager events");
            windows.NotifyOpening(true); windows.NotifyOpening(false); windows.NotifyClosed();
            Require(met == 1, "Events cannot pass the condition while a panel remains in its container");
            windows.Panel = false;
            Require(condition.CheckIsMet() && met == 1, "A subscribed condition needs its source notification after membership changes");
            windows.NotifyOpening(true);
            Require(met == 1, "The opening=true notification never fires completion");
            windows.NotifyOpening(false);
            Require(met == 2, "The opening=false notification resumes synchronously");
            windows.NotifyClosed();
            Require(met == 3, "The condition preserves original dispatch until the graph ends its subscription");
            condition.OnEnd();
            Require(windows.OpeningListeners == 0 && windows.ClosedListeners == 0, "OnEnd detaches both handlers");
            windows.NotifyClosed(); windows.NotifyOpening(false);
            Require(met == 3, "Ended conditions do not receive further notifications");
            masks.Dispose(); Destroy(canvas); Destroy(closing.gameObject); Destroy(hide);
        }
    }
}
