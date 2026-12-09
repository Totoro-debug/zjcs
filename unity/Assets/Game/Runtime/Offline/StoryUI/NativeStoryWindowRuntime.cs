using System;
using UnityEngine;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.WindowOperations;

namespace Zjcs.Offline.Story
{
    // Original WindowManager has application lifetime. Scene containers and
    // factories register/unregister without replacing its queue or identity.
    public sealed class NativeStoryWindowRuntime : MonoBehaviour
    {
        private WindowManager owned;
        public static event Action<WindowManager> Created;
        public static WindowManager GetOrCreate()
        {
            if (WindowManager.Instance != null) return WindowManager.Instance;
            var settings = Resources.Load<WindowQueuePrioritySettings>("Window/WindowQueuePrioritySettings");
            if (!settings) throw new InvalidOperationException("Original window queue priority settings are missing.");
            var lifetime = new GameObject("Original application window manager").AddComponent<NativeStoryWindowRuntime>();
            DontDestroyOnLoad(lifetime.gameObject);
            lifetime.owned = new WindowManager { WindowQueuePriorityProvider = new WindowQueuePriorityProvider { Settings = settings } };
            Created?.Invoke(lifetime.owned);
            return lifetime.owned;
        }
        private void OnDestroy() { owned?.Dispose(); owned = null; }
    }
}
