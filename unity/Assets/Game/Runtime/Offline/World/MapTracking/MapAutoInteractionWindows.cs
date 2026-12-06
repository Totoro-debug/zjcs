using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.Map13MiniMapWindows;

namespace Zjcs.Offline.World.MapTracking
{
    // The formal PopupWindow and blur-mask modules own animation and mask state.
    // The map supplies the same local player, native supporters and UI bindings.
    public sealed class MapAutoInteractionWindows : ITrackingAutoInteraction, IMapAutoInteractionUiServices,
        IMap13PopupWindowHost, IDisposable
    {
        sealed class Window { public GameObject Root; public PopupWindow Popup; public bool Closing; }
        readonly List<Window> windows = new List<Window>();
        readonly MapTrackingNativeAssets assets;
        readonly MapAutoInteractionSession session;
        readonly MapTrackingUiResources resources;
        readonly ITrackingItemIcons icons;
        readonly Transform parent;
        readonly GameObject staging;
        readonly WindowBlurMask mask;
        readonly CancellationTokenSource lifetime = new CancellationTokenSource();
        int sorting;
        bool disposed;
        public ITrackingPanelPlayer Player { get; }
        public int TiliId { get; }
        public bool IsStart => session.Handler.IsStart;
        public int WindowCount => windows.Count;
        public GAction<GameObject> OnWindowsOpening { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowOpened { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosing { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosed { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowFullScreenDisplayChanged { get; } = new GAction<GameObject>();
        public MapAutoInteractionWindows(MapTrackingNativeAssets assets, MapAutoInteractionSession session,
            ITrackingPanelPlayer player, int tiliId, MapTrackingUiResources resources, ITrackingItemIcons icons,
            Transform parent, IBlurManager blur)
        {
            this.assets = assets; this.session = session; Player = player; TiliId = tiliId;
            this.resources = resources; this.icons = icons; this.parent = parent;
            sorting = parent.GetComponentInParent<Canvas>().sortingOrder;
            staging = new GameObject("Inactive original hosting windows"); staging.SetActive(false); staging.transform.SetParent(parent, false);
            var maskRoot = UnityEngine.Object.Instantiate(assets.AutoWindowMask, staging.transform, false);
            maskRoot.SetActive(false); resources.Bind(maskRoot);
            mask = maskRoot.GetComponent<WindowBlurMask>(); mask.BlurManager = blur;
            maskRoot.transform.SetParent(parent, false);
        }
        public void Stop() => session.Handler.Stop();
        public IDisposable SubscribeAutoState(Action<AutoInteractionStatesUpdatedEventData> callback)
        {
            session.StateUpdated += callback;
            return new Subscription(() => session.StateUpdated -= callback);
        }
        public void OpenTouchDialog(TrackingAutoTouchRequest request, long total)
        {
            var supporter = request == null ? session.Handler.AutonInteractionSupporter as IAutoTouchSupporter : session.Rules.CreateTouch(request);
            Open(assets.AutoTouchDialog, root => {
                var dialog = root.GetComponent<AutoInteractionTouchItemDialog>();
                if (request == null) dialog.Init(total); else dialog.Init(supporter, total);
            }).Forget(Report);
        }
        public void OpenKillDialog(TrackingAutoKillRequest request)
        {
            var supporter = request == null ? session.Handler.AutonInteractionSupporter as IAutoKillSupporter : session.Rules.CreateKill(request);
            Open(assets.AutoKillDialog, root => {
                var dialog = root.GetComponent<AutoInteractionKillMonsterDialog>();
                if (request == null) dialog.Init(); else dialog.Init(supporter);
            }).Forget(Report);
        }
        async UniTask Open(GameObject prefab, Action<GameObject> initialize)
        {
            if (disposed) throw new ObjectDisposedException(nameof(MapAutoInteractionWindows));
            var root = UnityEngine.Object.Instantiate(prefab, staging.transform, false);
            root.SetActive(false); resources.Bind(root);
            var popup = root.GetComponent<PopupWindow>(); popup.WindowManager = this;
            foreach (var dialog in root.GetComponentsInChildren<AutoInteractionDialog>(true)) { dialog.Services = this; dialog.MapAutoInteractionHandler = session.Handler; }
            foreach (var dialog in root.GetComponentsInChildren<AutoInteractionTouchItemDialog>(true)) {
                dialog.Services = this; dialog.MapAutoInteractionHandler = session.Handler; dialog.ItemIconManager = icons;
            }
            foreach (var dialog in root.GetComponentsInChildren<AutoInteractionKillMonsterDialog>(true)) {
                dialog.Services = this; dialog.MapAutoInteractionHandler = session.Handler; dialog.ItemIconManager = icons; dialog.ResourceLoader = resources;
            }
            initialize(root);
            var window = new Window { Root = root, Popup = popup }; windows.Add(window);
            root.transform.SetParent(parent, false);
            int order = sorting += 2;
            try
            {
                await mask.Prepare(popup, false, lifetime.Token);
                if (disposed) return;
                // WindowBlurMask expires windows outside Showing/Show. Attach
                // from the original showing event, after PopupWindow sets state.
                Action<PopupWindow> attach = target => {
                    target.Canvas.overrideSorting = true; target.Canvas.sortingOrder = order;
                    mask.AttachToWindow(target); mask.Canvas.sortingOrder = order - 1;
                };
                popup.OnShowing += attach;
                try { await popup.Show(); }
                finally { popup.OnShowing -= attach; }
            }
            catch { Remove(window); throw; }
        }
        public void Close(GameObject child)
        {
            var window = windows.LastOrDefault(item => item.Root && (item.Root == child || child.transform.IsChildOf(item.Root.transform)));
            if (window != null) Close(window.Root, false);
        }
        public void Close(GameObject root, bool instant)
        {
            var window = windows.SingleOrDefault(item => item.Root == root);
            if (window == null || window.Closing) return;
            window.Closing = true; CloseAsync(window, instant).Forget(Report);
        }
        async UniTask CloseAsync(Window window, bool instant)
        {
            try { await window.Popup.Hide(instant); }
            finally { Remove(window); }
        }
        void Remove(Window window)
        {
            if (!windows.Remove(window)) return;
            if (mask && mask.AttachWindow == window.Popup)
            {
                mask.UnattachToWindow();
                var previous = windows.LastOrDefault(item => !item.Closing && item.Popup);
                if (previous != null) mask.AttachToWindow(previous.Popup);
            }
            if (window.Root) { window.Root.SetActive(false); UnityEngine.Object.Destroy(window.Root); }
        }
        void Report(Exception error) { if (!(disposed && error is OperationCanceledException)) Debug.LogException(error); }
        public void Dispose()
        {
            if (disposed) return; disposed = true; lifetime.Cancel();
            foreach (var window in windows.ToArray()) Remove(window);
            if (mask) UnityEngine.Object.Destroy(mask.gameObject);
            if (staging) UnityEngine.Object.Destroy(staging);
            lifetime.Dispose();
        }
        sealed class Subscription : IDisposable
        {
            Action dispose;
            public Subscription(Action dispose) => this.dispose = dispose;
            public void Dispose() { dispose?.Invoke(); dispose = null; }
        }
    }
}
