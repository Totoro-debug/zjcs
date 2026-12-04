using System;
using Home = Zjcs.Official.HomeCamera;
using Native = Zjcs.Official.World.NativeCamera;

namespace Zjcs.Offline.World.NativeCamera
{
    // Share the official input recognizers and their UI raycasts, thresholds,
    // operation order and blocking. Only the isolated consumer types differ.
    public sealed class WorldCameraInputBinding : IDisposable
    {
        private readonly Home.IInputOperationModule source;
        private readonly OfflineCameraInput destination;
        private bool disposed;

        public WorldCameraInputBinding(Home.IInputOperationModule source, OfflineCameraInput destination)
        {
            this.source = source ?? throw new ArgumentNullException(nameof(source));
            this.destination = destination ?? throw new ArgumentNullException(nameof(destination));
            source.HookOnInput<Home.OnIgnoreUIDragBeginResult>(DragBegin);
            source.HookOnInput<Home.OnIgnoreUIZoomBeginResult>(ZoomBegin);
            source.HookOnInput<Home.OnGlobalDragResult>(Drag);
            source.HookOnInput<Home.OnGlobalDragEndResult>(DragEnd);
            source.HookOnInput<Home.OnGameObjectDragBeginResult>(ObjectDragBegin);
            source.HookOnInput<Home.OnGameObjectDragEndResult>(ObjectDragEnd);
            source.HookOnInput<Home.OnGameObjectZoomBeginResult>(ObjectZoomBegin);
            source.HookOnInput<Home.OnGameObjectZoomResult>(ObjectZoom);
            source.HookOnInput<Home.OnGameObjectZoomEndResult>(ObjectZoomEnd);
        }

        private void Send<T>(T result) where T : Native.IInputOperationResult
        { if (!disposed) destination.Dispatch(result); }
        private void DragBegin(Home.OnIgnoreUIDragBeginResult result) => Send(new Native.OnIgnoreUIDragBeginResult(result.ScreenPos));
        private void ZoomBegin(Home.OnIgnoreUIZoomBeginResult result) => Send(new Native.OnIgnoreUIZoomBeginResult(result.ScreenPos, result.ZoomFactor));
        private void Drag(Home.OnGlobalDragResult result) => Send(new Native.OnGlobalDragResult(result.BeginScreenPos, result.DraggingScreenPos, result.Moved));
        private void DragEnd(Home.OnGlobalDragEndResult result) => Send(new Native.OnGlobalDragEndResult(result.BeginScreenPos, result.EndScreenPos));
        private void ObjectDragBegin(Home.OnGameObjectDragBeginResult result)
            => Send<Native.OnGameObjectDragBeginResult>(new Native.GameObjectInputResult(result.Value.Target, result.Value.WorldPos));
        private void ObjectDragEnd(Home.OnGameObjectDragEndResult result)
            => Send<Native.OnGameObjectDragEndResult>(new Native.GameObjectInputResult(result.Value.Target, result.Value.WorldPos));
        private void ObjectZoomBegin(Home.OnGameObjectZoomBeginResult result) => Send(new Native.OnGameObjectZoomBeginResult(result.Target, result.WorldPos, result.ZoomFactor));
        private void ObjectZoom(Home.OnGameObjectZoomResult result) => Send(new Native.OnGameObjectZoomResult(result.Target, result.WorldPos, result.ZoomFactor));
        private void ObjectZoomEnd(Home.OnGameObjectZoomEndResult result) => Send(new Native.OnGameObjectZoomEndResult(result.Target, result.WorldPos, result.ZoomFactor));

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            source.UnhookOnInput<Home.OnIgnoreUIDragBeginResult>(DragBegin);
            source.UnhookOnInput<Home.OnIgnoreUIZoomBeginResult>(ZoomBegin);
            source.UnhookOnInput<Home.OnGlobalDragResult>(Drag);
            source.UnhookOnInput<Home.OnGlobalDragEndResult>(DragEnd);
            source.UnhookOnInput<Home.OnGameObjectDragBeginResult>(ObjectDragBegin);
            source.UnhookOnInput<Home.OnGameObjectDragEndResult>(ObjectDragEnd);
            source.UnhookOnInput<Home.OnGameObjectZoomBeginResult>(ObjectZoomBegin);
            source.UnhookOnInput<Home.OnGameObjectZoomResult>(ObjectZoom);
            source.UnhookOnInput<Home.OnGameObjectZoomEndResult>(ObjectZoomEnd);
        }
    }
}
