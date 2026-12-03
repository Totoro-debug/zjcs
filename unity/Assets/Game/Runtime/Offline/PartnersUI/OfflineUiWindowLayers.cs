using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Offline.PartnersUI
{
    // Fixed overlays keep their original canvas order. They do not raise the
    // local WindowContainer stack when another popup opens beneath them.
    public static class OfflineUiWindowLayers
    {
        private static readonly Dictionary<Transform, int> overlays = new Dictionary<Transform, int>();

        public static IDisposable RegisterOverlay(Transform root)
        {
            if (!root) throw new ArgumentNullException(nameof(root));
            overlays.TryGetValue(root, out int count);
            overlays[root] = count + 1;
            return new Registration(root);
        }

        public static bool ParticipatesInWindowStack(Canvas canvas)
        {
            if (!canvas || canvas.sortingOrder >= short.MaxValue) return false;
            foreach (var entry in overlays)
                if (entry.Key && (canvas.transform == entry.Key || canvas.transform.IsChildOf(entry.Key))) return false;
            return true;
        }

        private sealed class Registration : IDisposable
        {
            private Transform root;
            internal Registration(Transform root) => this.root = root;
            public void Dispose()
            {
                var previous = root;
                root = null;
                if (ReferenceEquals(previous, null)) return;
                if (!overlays.TryGetValue(previous, out int count)) return;
                if (count == 1) overlays.Remove(previous);
                else overlays[previous] = count - 1;
            }
        }
    }
}
