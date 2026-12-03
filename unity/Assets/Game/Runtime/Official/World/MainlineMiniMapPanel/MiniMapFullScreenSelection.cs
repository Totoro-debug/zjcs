using System;
using UnityEngine;

namespace Zjcs.Official.World.Map13MiniMap
{
    public abstract class MiniMapFullScreenSelection<TView> where TView : class
    {
        private readonly int currentMapClassId;
        private readonly TView current;
        private readonly UnityEngine.Object logContext;
        private TView selected;

        protected MiniMapFullScreenSelection(int currentMapClassId, TView current, UnityEngine.Object logContext)
        {
            this.currentMapClassId = currentMapClassId;
            this.current = current;
            this.logContext = logContext;
        }

        public int SelectedMapClassId { get; private set; }

        public bool TrySelect(int mapClassId)
        {
            if (selected != null && SelectedMapClassId == mapClassId) return false;

            TView next = current;
            if (mapClassId != currentMapClassId)
            {
                try { next = MountPreview(mapClassId, current); }
                catch (Exception error)
                {
                    Debug.LogWarning($"Minimap switch to map {mapClassId} failed: {error.Message}", logContext);
                    return false;
                }
                if (next == null) return false;
            }

            Detach(closing: false);
            selected = next;
            SelectedMapClassId = mapClassId;
            Show(next, mapClassId);
            return true;
        }

        public void Close()
        {
            try { Detach(closing: true); }
            finally { RestoreCurrent(current); }
        }

        private void Detach(bool closing)
        {
            var previous = selected;
            bool wasCurrent = SelectedMapClassId == currentMapClassId;
            selected = null;
            SelectedMapClassId = 0;
            if (previous == null) return;

            try { Hide(previous, wasCurrent, closing); }
            finally
            {
                if (!wasCurrent) ReleasePreview(previous);
            }
        }

        protected abstract TView MountPreview(int mapClassId, TView current);
        protected abstract void Show(TView view, int mapClassId);
        protected abstract void Hide(TView view, bool isCurrent, bool closing);
        protected abstract void ReleasePreview(TView view);
        protected abstract void RestoreCurrent(TView view);
    }
}
