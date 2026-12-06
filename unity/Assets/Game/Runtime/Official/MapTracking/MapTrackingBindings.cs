using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MapTracking
{
    public interface ITrackingCamera
    {
        Vector3 GetViewPos();
        void SetViewPos(Vector3 position);
    }
    public interface ITrackingResources
    {
        IProfessionAssetOperation<Sprite> LoadSprite(string address);
        IProfessionAssetOperation<GameObject> LoadPrefab(string address);
    }
    // Explicit map-owned lifecycle in place of the online scene-scope container.
    public abstract class MapTrackingService : IDisposable
    {
        private bool initialized, active, disposed;
        public void Start()
        {
            if (disposed) throw new ObjectDisposedException(GetType().Name);
            if (!initialized) { Initialize(); initialized = true; }
            if (!active) { active = true; OnActivate(); }
        }
        public void Stop()
        {
            if (disposed) return;
            if (active) { active = false; OnDeactivate(); }
            disposed = true;
            Dispose();
        }
        void IDisposable.Dispose() => Stop();
        protected virtual void Initialize() { }
        protected virtual void Dispose() { }
        protected virtual void OnActivate() { }
        protected virtual void OnDeactivate() { }
    }
    internal static class TrackingCanvas
    {
        // Original UIUtils.WorldToUIPos(Vector3,Canvas,Camera).
        public static Vector3 WorldToUIPos(Vector3 pos, Canvas canvas, Camera camera)
        {
            Rect pixelRect = canvas.pixelRect;
            Vector3 viewport = camera.WorldToViewportPoint(pos);
            Vector3 local = new Vector3(pixelRect.width / canvas.scaleFactor * (viewport.x - .5f),
                pixelRect.height / canvas.scaleFactor * (viewport.y - .5f), 0f);
            return canvas.transform.TransformPoint(local);
        }
    }
}
