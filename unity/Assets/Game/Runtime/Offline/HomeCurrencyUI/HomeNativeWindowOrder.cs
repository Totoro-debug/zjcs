using System;
using UnityEngine;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.HomeCurrencyUI
{
    public static class HomeNativeWindowOrder
    {
        // Original WindowContainer sequencing spans all active home popups.
        // Border and frame canvases do not participate in the window stack.
        public static void Show(Canvas container, WorldPopupWindow popup)
        {
            int order = container.sortingOrder;
            foreach (var current in container.GetComponentsInChildren<WorldPopupWindow>())
                if (current != popup && current.Canvas)
                    order = Math.Max(order, current.Canvas.sortingOrder);
            popup.SetCanvasSortingOrder(order + 10);
        }
    }
}
