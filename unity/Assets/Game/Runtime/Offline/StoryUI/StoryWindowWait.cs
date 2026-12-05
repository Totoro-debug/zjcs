using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.StoryMasks;

namespace Zjcs.Offline.Story
{
    // WindowManager's consumed state and events. The window host must provide
    // its operation queue and original container membership. InternalClose
    // removes membership before awaiting the window's hide animation.
    public interface IStoryWindowState
    {
        bool IsPopingUp { get; }
        bool OpeningWindow { get; }
        bool HasWindowType(int windowType);
        event Action<bool> OnOpeningWindowStateChanged;
        event Action<GameObject> OnWindowClosed;
    }

    public static class StoryWindowWait
    {
        public static bool IsAllNoTipWinClosed(IStoryWindowState windows)
        {
            if (windows.IsPopingUp) return false;
            if (windows.HasWindowType(1) || windows.HasWindowType(2)) return false;
            return true;
        }

        // WaitAllNoTipWindowClosedNode.InternalRun, with its original UniTask
        // yield timing, immediate exit, mask changes and cancellation cleanup.
        public static async UniTask Wait(Func<IStoryWindowState> windows, IStoryMaskManager masks, CancellationToken token)
        {
            if (IsAllNoTipWinClosed(windows())) return;
            masks.Reset();
            bool fullMaskOn = false;
            try
            {
                while (!IsAllNoTipWinClosed(windows()))
                {
                    SetFullMask(windows().OpeningWindow);
                    await UniTask.Yield(token, false);
                }
            }
            finally { SetFullMask(false); }

            void SetFullMask(bool isOn)
            {
                if (isOn != fullMaskOn)
                {
                    fullMaskOn = isOn;
                    masks.SetInvisibleMask(isOn);
                }
            }
        }
    }

    // The graph adapter owns OnStart/OnEnd. Event dispatch stays synchronous;
    // completion does not add a polling frame or implicitly remove listeners.
    public sealed class AllNoTipWinClosedCondition
    {
        private readonly Func<IStoryWindowState> windows;
        public event Action<AllNoTipWinClosedCondition> OnMet;
        public AllNoTipWinClosedCondition(Func<IStoryWindowState> windows) => this.windows = windows;
        public bool CheckIsMet() => StoryWindowWait.IsAllNoTipWinClosed(windows());
        public void OnStart()
        {
            if (CheckIsMet()) { FireMet(); return; }
            windows().OnOpeningWindowStateChanged += OnOpeningStatusChanged;
            windows().OnWindowClosed += OnWinClosed;
        }
        public void OnEnd()
        {
            if (windows() != null)
            {
                windows().OnOpeningWindowStateChanged -= OnOpeningStatusChanged;
                windows().OnWindowClosed -= OnWinClosed;
            }
        }
        private void OnWinClosed(GameObject panel) { if (CheckIsMet()) FireMet(); }
        private void OnOpeningStatusChanged(bool value) { if (!value && CheckIsMet()) FireMet(); }
        private void FireMet() => OnMet?.Invoke(this);
    }
}
