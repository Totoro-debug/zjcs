using System;
using UnityEngine;

namespace Zjcs.Official.WorldUI
{
    // Existing typed UI components can use the one original popup owner without
    // running a second animation graph or maintaining another window state.
    public interface IWorldPopupWindowDriver : IDisposable
    {
        WorldPopupWindow.EState State { get; }
        bool IsPause { get; }
        bool FullScreenDisplay { get; }
        bool CloseByClickMask { get; set; }
        int MaskType { get; }
        int WindowType { get; }
        event Action Showing, Hiding, Shown, Hidden, SortingOrderChanged;
        event Action<GameObject> Paused, Resumed;
        void Show();
        void Hide(Action completed);
        bool Pause();
        bool Resume();
        void SetMaskClickAction(Action action);
        void OnMaskClick();
        void SetCanvasSortingOrder(int order);
    }
}
