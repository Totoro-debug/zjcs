using System;
using UnityEngine;
namespace Zjcs.Official.MainlandUI
{
    // Original global zoom/input and UI-camera boundaries, supplied by the
    // formal scene container before the original OnEnable subscription.
    public interface IMainlandScalableInput
    {
        Camera UiCamera { get; }
        int TouchCount { get; }
        void HookOnZoom(Action<OnGlobalZoomResult> listener);
        void UnhookOnZoom(Action<OnGlobalZoomResult> listener);
    }
}
