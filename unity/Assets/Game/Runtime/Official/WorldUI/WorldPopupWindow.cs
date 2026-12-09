using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace Zjcs.Official.WorldUI
{
    // PopupWindow's original clip graph and show/hide order, with local coroutine completion.
    [RequireComponent(typeof(Animator), typeof(CanvasGroup))]
    public sealed class WorldPopupWindow : MonoBehaviour
    {
        public enum EState { None, Showing, Show, Hiding, Hide }
        private EState localState;
        public EState State { get => nativeDriver?.State ?? localState; private set => localState = value; }
        public bool IsVisible => gameObject.activeSelf;
        public string WindowName { get; set; }
        public AnimationClip mShowClip, mHideClip, mLoopClip;
        public event Action<WorldPopupWindow> OnShowing, OnHiding, OnShow, OnHide;
        public static event Action<WorldPopupWindow> DisplayStateChanged;
        public WorldGAction OnCanvasSortingOrderChanged = new WorldGAction();
        public WorldGAction OnWindowDestory = new WorldGAction();
        private Canvas mCanvas;
        public Canvas Canvas => mCanvas != null ? mCanvas : (mCanvas = GetComponent<Canvas>());
        private PlayableGraph graph;
        private AnimationPlayableOutput output;
        private Coroutine transition;
        private bool closing;
        private float mShowStartTime;
        private Action mMaskClickAction;
        private Playable lastPlayable;
        private bool localPause;
        public bool IsPause { get => nativeDriver?.IsPause ?? localPause; private set => localPause = value; }
        private IWorldPopupWindowDriver nativeDriver;
        public bool HasNativeDriver => nativeDriver != null;
        public void BindNativeDriver(IWorldPopupWindowDriver driver)
        {
            if (nativeDriver != null) throw new InvalidOperationException("Original popup lifecycle is already bound.");
            nativeDriver = driver ?? throw new ArgumentNullException(nameof(driver));
            driver.Showing += () => OnShowing?.Invoke(this);
            driver.Hiding += () => OnHiding?.Invoke(this);
            driver.Shown += () => OnShow?.Invoke(this);
            driver.Hidden += () => OnHide?.Invoke(this);
            driver.SortingOrderChanged += () => OnCanvasSortingOrderChanged.Invoke();
            driver.Paused += window => OnPauseEvent?.Invoke(window);
            driver.Resumed += window => OnResumeEvent?.Invoke(window);
            if (graph.IsValid()) graph.Destroy();
        }
        public event Action<GameObject> OnPauseEvent, OnResumeEvent;
        [SerializeField] private bool mCloseByClickMask;
        [SerializeField] private int mMaskType;
        [SerializeField] private int mWindowType;
        [SerializeField] private bool mFullScreen;
        public int MaskType => nativeDriver?.MaskType ?? mMaskType;
        public int WindowType => nativeDriver?.WindowType ?? mWindowType;
        public bool FullScreenDisplay => nativeDriver?.FullScreenDisplay ?? (mFullScreen || mMaskType == 3);
        public bool CloseByClickMask { get => nativeDriver?.CloseByClickMask ?? mCloseByClickMask; set { if (nativeDriver != null) nativeDriver.CloseByClickMask = value; else mCloseByClickMask = value; } }

        private void Awake()
        {
            if (nativeDriver != null) return;
            graph = PlayableGraph.Create(name);
            graph.SetTimeUpdateMode(DirectorUpdateMode.GameTime);
            output = AnimationPlayableOutput.Create(graph, name, GetComponent<Animator>());
        }

        private void OnEnable() { if (nativeDriver != null) return; graph.Play(); DisplayStateChanged?.Invoke(this); }
        private void OnDisable() { if (nativeDriver != null) return; if (graph.IsValid()) graph.Stop(); DisplayStateChanged?.Invoke(this); }
        private void OnDestroy()
        {
            if (graph.IsValid()) graph.Destroy();
            nativeDriver?.Dispose(); nativeDriver = null;
            OnWindowDestory.SafeInvoke();
            DisplayStateChanged?.Invoke(this);
        }

        public void Show()
        {
            if (nativeDriver != null) { nativeDriver.Show(); return; }
            closing = false;
            if (transition != null) StopCoroutine(transition);
            mShowStartTime = Time.time;
            State = EState.Showing;
            OnShowing?.Invoke(this);
            transition = StartCoroutine(Transition(mShowClip, () => { State = EState.Show; OnShow?.Invoke(this); DisplayStateChanged?.Invoke(this); Play(mLoopClip); }, true));
            // Bind a newly created graph before its first timed frame. A cold
            // Windows UI load can consume the short show interval before that
            // first animation evaluation, leaving authored child groups hidden.
            // Sample time zero without advancing the original clip or timer.
            if (mShowClip != null) graph.Evaluate(0f);
        }

        public void Hide(Action completed)
        {
            if (nativeDriver != null) { nativeDriver.Hide(completed); return; }
            if (closing) return;
            closing = true;
            State = EState.Hiding;
            if (transition != null) StopCoroutine(transition);
            OnHiding?.Invoke(this);
            DisplayStateChanged?.Invoke(this);
            transition = StartCoroutine(Transition(mHideClip, () =>
            {
                State = EState.Hide;
                gameObject.SetActive(false);
                OnHide?.Invoke(this);
                completed?.Invoke();
            }, false));
        }

        public void SetMaskClickAction(Action action) { if (nativeDriver != null) nativeDriver.SetMaskClickAction(action); else mMaskClickAction = action; }

        public bool Pause()
        {
            if (nativeDriver != null) return nativeDriver.Pause();
            if (IsPause) return false;
            IsPause = true;
            lastPlayable = output.GetSourcePlayable();
            output.SetSourcePlayable(Playable.Null);
            SetCanvasEnable(false);
            OnPauseEvent?.Invoke(gameObject);
            return true;
        }

        public bool Resume()
        {
            if (nativeDriver != null) return nativeDriver.Resume();
            if (!IsPause) return false;
            IsPause = false;
            SetCanvasEnable(true);
            if (lastPlayable.IsValid()) output.SetSourcePlayable(lastPlayable);
            OnResumeEvent?.Invoke(gameObject);
            return true;
        }

        private void SetCanvasEnable(bool enable)
        {
            var group = GetComponent<CanvasGroup>();
            group.alpha = enable ? 1f : 0f;
            group.interactable = enable;
            group.blocksRaycasts = enable;
        }

        public void SetCanvasSortingOrder(int order)
        {
            if (nativeDriver != null) { nativeDriver.SetCanvasSortingOrder(order); return; }
            Canvas.overrideSorting = true;
            Canvas.sortingOrder = order;
            OnCanvasSortingOrderChanged.Invoke();
        }

        public void OnMaskClick()
        {
            if (nativeDriver != null) { nativeDriver.OnMaskClick(); return; }
            if (!CanCloseByMask()) return;
            if (mMaskClickAction != null) mMaskClickAction();
            else Hide(null);
        }

        private bool CanCloseByMask()
        {
            if (!CloseByClickMask) return false;
            if (Time.time - mShowStartTime <= .5f) return false;
            return true;
        }

        private IEnumerator Transition(AnimationClip clip, Action completed, bool supportPause)
        {
            Play(clip);
            if (clip != null)
            {
                float remaining = clip.length;
                while (remaining > 0f)
                {
                    yield return null;
                    if (!(IsPause & supportPause)) remaining -= Time.deltaTime;
                }
                // The original PlayPlayable yields once after the clip duration
                // so its last animation update is applied before switching clips.
                yield return null;
            }
            transition = null;
            completed?.Invoke();
        }

        private void Play(AnimationClip clip)
        {
            if (clip == null) return;
            Playable source = output.GetSourcePlayable();
            if (source.IsValid()) source.Destroy();
            AnimationClipPlayable playable = AnimationClipPlayable.Create(graph, clip);
            output.SetSourcePlayable(playable);
            playable.SetTime(0);
        }
    }
}
