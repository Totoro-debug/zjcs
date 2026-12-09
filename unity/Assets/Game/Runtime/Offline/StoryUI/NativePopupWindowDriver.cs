using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.Story
{
    public sealed class NativePopupWindowDriver : IWorldPopupWindowDriver
    {
        private readonly PopupWindow popup;
        private readonly IMap13PopupWindowHost manager;
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        public WorldPopupWindow.EState State => (WorldPopupWindow.EState)(int)popup.State;
        public bool IsPause => popup.IsPause;
        public bool FullScreenDisplay => popup.FullScreenDisplay;
        public bool CloseByClickMask { get => popup.CloseByClickMask; set => popup.CloseByClickMask = value; }
        public int MaskType => (int)popup.MaskType;
        public int WindowType => (int)popup.WindowType;
        public event Action Showing, Hiding, Shown, Hidden, SortingOrderChanged;
        public event Action<GameObject> Paused, Resumed;
        public NativePopupWindowDriver(PopupWindow popup, IMap13PopupWindowHost manager)
        {
            this.popup = popup ? popup : throw new ArgumentNullException(nameof(popup));
            this.manager = manager ?? throw new ArgumentNullException(nameof(manager));
            subscriptions.Add(popup.OnShowing.Subscribe(_ => Showing?.Invoke()));
            subscriptions.Add(popup.OnHiding.Subscribe(_ => Hiding?.Invoke()));
            subscriptions.Add(popup.OnShow.Subscribe(_ => Shown?.Invoke()));
            subscriptions.Add(popup.OnHide.Subscribe(_ => Hidden?.Invoke()));
            subscriptions.Add(popup.OnPauseEvent.Subscribe(window => Paused?.Invoke(window)));
            subscriptions.Add(popup.OnResumeEvent.Subscribe(window => Resumed?.Invoke(window)));
            subscriptions.Add(popup.OnCanvasSortingOrderChanged.Subscribe(() => SortingOrderChanged?.Invoke()));
        }
        public void Show()
        {
            // Creation/show is queued by the original factory. Existing view
            // callbacks may ask to show again during the native show sequence.
            if (popup.State != PopupWindow.EState.Showing && popup.State != PopupWindow.EState.Show)
                throw new InvalidOperationException("Open the original popup through its owning window factory.");
        }
        public void Hide(Action completed)
        {
            if (popup.State == PopupWindow.EState.Hide || popup.State == PopupWindow.EState.Hiding) return;
            if (completed != null)
            {
                Action<PopupWindow> once = null;
                once = value => { popup.OnHide -= once; completed(); };
                popup.OnHide += once;
            }
            manager.Close(popup.gameObject, false);
        }
        public bool Pause() => popup.Pause();
        public bool Resume() => popup.Resume();
        public void SetMaskClickAction(Action action) => popup.SetMaskClickAction(action);
        public void OnMaskClick() => popup.OnMaskClick();
        public void SetCanvasSortingOrder(int order) => popup.SetCanvasSortingOrder(order);
        public void Dispose() { foreach (var subscription in subscriptions) subscription.Dispose(); subscriptions.Clear(); }
    }
}
