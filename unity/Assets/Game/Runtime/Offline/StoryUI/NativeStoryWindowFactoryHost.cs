using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.World.Map13MiniMapWindows;

namespace Zjcs.Offline.Story
{
    // Local asset/injection port for the complete original PopupWindowsFactory.
    // Bound inactive prototypes keep original asset bytes and user UI untouched.
    public sealed class NativeStoryWindowFactoryHost : IWindowFactoryHost, IWindowContainerApplication, IDisposable
    {
        private sealed class Asset : IWindowAssetOperation
        {
            public GameObject Result { get; set; }
            public object Current => null;
            public bool MoveNext() => false;
            public void Reset() { }
            public void Release(bool tryUnloadAsset) { }
        }
        private readonly NativeStoryWindowBindings bindings;
        private readonly IMap13PopupWindowHost manager;
        private readonly string resourcePrefix;
        private readonly Action<GameObject, string> inject;
        private readonly GameObject prototypes;
        private readonly Dictionary<string, GameObject> loaded = new Dictionary<string, GameObject>(StringComparer.Ordinal);
        private bool disposed;
        public GAction OnLowMemory { get; } = new GAction();

        public NativeStoryWindowFactoryHost(NativeStoryWindowBindings bindings, IMap13PopupWindowHost manager,
            string resourcePrefix, Action<GameObject, string> inject = null)
        {
            this.bindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
            this.manager = manager ?? throw new ArgumentNullException(nameof(manager));
            this.resourcePrefix = resourcePrefix ?? throw new ArgumentNullException(nameof(resourcePrefix));
            this.inject = inject;
            prototypes = new GameObject("Original local window assets");
            prototypes.SetActive(false);
            Application.lowMemory += LowMemory;
        }
        private void LowMemory() => OnLowMemory.SafeInvoke();
        public IWindowAssetOperation LoadAssetAsync(string originalPath)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeStoryWindowFactoryHost));
            if (!loaded.TryGetValue(originalPath, out var prototype))
            {
                string name = bindings.PrefabNameForAssetPath(originalPath);
                var source = Resources.Load<GameObject>(resourcePrefix + name);
                if (!source) throw new InvalidOperationException("Original local window prefab is missing: " + originalPath);
                prototype = UnityEngine.Object.Instantiate(source, prototypes.transform, false);
                prototype.name = name;
                prototype.SetActive(false);
                bindings.BindPopup(prototype, name, manager);
                loaded.Add(originalPath, prototype);
            }
            return new Asset { Result = prototype };
        }
        public GameObject InstantiateInactive(GameObject prefab, Transform parent, bool worldPositionStays)
            => UnityEngine.Object.Instantiate(prefab, parent, worldPositionStays);
        public void InjectGameObject(GameObject instance)
        {
            if (instance.activeInHierarchy) throw new InvalidOperationException("Inject original popup services before activation.");
            foreach (var popup in instance.GetComponentsInChildren<PopupWindow>(true)) popup.WindowManager = manager;
            NativeStoryWindowBindings.BindViewDrivers(instance, manager);
            inject?.Invoke(instance, instance.name);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Application.lowMemory -= LowMemory;
            loaded.Clear();
            UnityEngine.Object.Destroy(prototypes);
        }
    }
}
