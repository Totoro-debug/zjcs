using System;
using UnityEngine;

namespace Zjcs.Offline.ProfessionUI
{
    // The original application-service boundary. A player/home refresh is not a
    // low-memory notification and must not evict pooled appearance resources.
    public static class OfflineProfessionApplicationEvents
    {
        public static IDisposable SubscribeLowMemory(Action callback)
        {
            if (callback == null) throw new ArgumentNullException(nameof(callback));
            Application.LowMemoryCallback handler = () => callback();
            Application.lowMemory += handler;
            return new Subscription(() => Application.lowMemory -= handler);
        }

        private sealed class Subscription : IDisposable
        {
            private Action release;
            internal Subscription(Action release) => this.release = release;
            public void Dispose()
            {
                Action action = release;
                release = null;
                action?.Invoke();
            }
        }
    }
}
