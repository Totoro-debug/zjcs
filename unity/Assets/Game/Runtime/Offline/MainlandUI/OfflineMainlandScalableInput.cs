using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.MainlandUI;
using MainlandZoom = Zjcs.Official.MainlandUI.OnGlobalZoomResult;
using CameraZoom = Zjcs.Official.HomeCamera.OnGlobalZoomResult;

namespace Zjcs.Offline.MainlandUI
{
    // Reuse the formal global pinch operation and callback ordering. Only the
    // namespace-level result DTO differs between the original component ports.
    public sealed class OfflineMainlandScalableInput : IMainlandScalableInput, IDisposable
    {
        private readonly InputOperationModule input;
        private readonly Dictionary<Action<MainlandZoom>, Action<CameraZoom>> callbacks = new Dictionary<Action<MainlandZoom>, Action<CameraZoom>>();
        public Camera UiCamera { get; }
        public int TouchCount => CameraPointerInput.TouchCount;
        public OfflineMainlandScalableInput(Camera camera)
        {
            UiCamera = camera ? camera : throw new ArgumentNullException(nameof(camera));
            input = new InputOperationModule(new IInputOperation[] { new GlobalZoomOperation() }) { Enable = true };
        }
        public void HookOnZoom(Action<MainlandZoom> listener)
        {
            if (callbacks.ContainsKey(listener)) throw new InvalidOperationException("Duplicate mainland zoom subscription.");
            Action<CameraZoom> forward = value => listener(new MainlandZoom(value.ScreenPos, value.ZoomFactor));
            callbacks.Add(listener, forward); input.HookOnInput(forward);
        }
        public void UnhookOnZoom(Action<MainlandZoom> listener)
        {
            if (!callbacks.TryGetValue(listener, out var forward)) return;
            input.UnhookOnInput(forward); callbacks.Remove(listener);
        }
        public void Tick() => input.Update();
        public void Dispose()
        { input.Enable = false; foreach (var forward in callbacks.Values) input.UnhookOnInput(forward); callbacks.Clear(); }
    }
}
