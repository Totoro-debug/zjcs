using System;
using UnityEngine;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;

namespace Zjcs.Offline.World.MainlineStoryPlayables
{
    // A map-owned DI boundary around the original manager/center/FIFO pools.
    // Custom pools and nested effect requests share this map's DI boundary.
    public sealed class MainlineStoryPlayableScope : MonoBehaviour, IStoryPlayableInstanceFactory, IDisposable
    {
        private MyPlayableCenter center;
        private MyPlayableManager manager;
        private GameObject staging;
        private GAction lowMemory;
        private bool disposed;
        private Func<Transform,IStoryPlayableInstanceFactory> previousFactory, resolver;
        public MyPlayableManager Manager => manager;
        public Action<GameObject> Inject { get; set; }

        public static MainlineStoryPlayableScope AttachTo(GameObject owner, string stagingName = "Mainline original playable injection")
        {
            var scope = owner.AddComponent<MainlineStoryPlayableScope>();
            try
            {
                scope.Initialize(stagingName);
                return scope;
            }
            catch
            {
                scope.Dispose();
                Destroy(scope);
                throw;
            }
        }

        public void Initialize(string stagingName = "Mainline original playable injection")
        {
            if (manager != null || disposed) throw new InvalidOperationException("Mainline story playable scope is not new.");
            center = new MyPlayableCenter();
            lowMemory = new GAction();
            staging = new GameObject(stagingName);
            staging.SetActive(false); staging.transform.SetParent(transform, false);
            manager = new MyPlayableManager { ScopeRoot = gameObject, InstanceFactory = this,
                MyPlayableCenter = center, LowMemory = lowMemory };
            manager.Initialize();
            manager.SetObjectPool(new GamePrefabTypeSetPools<MyPlayable, GameObjectPoolBase<MyPlayable>>(
                manager.PlayableSlot, (root, prefab) => new GameObjectPool<MyPlayable>(root,
                    (slot, unused, autoActive) =>
                    {
                        var instance = Instantiate(prefab, slot, false);
                        if (autoActive) instance.SetActive(true);
                        return instance;
                    }, prefab.name)));
            Application.lowMemory += OnLowMemory;
            previousFactory = StoryPlayableInstantiation.Resolve;
            resolver = scope => {
                var inherited = previousFactory?.Invoke(scope);
                if (inherited != null) return inherited;
                return !disposed && scope && (scope == transform || scope.IsChildOf(transform)) ? this : null;
            };
            StoryPlayableInstantiation.Resolve = resolver;
        }

        public GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays)
        {
            if (disposed || !staging || center == null) throw new ObjectDisposedException(nameof(MainlineStoryPlayableScope));
            var instance = UnityEngine.Object.Instantiate(prefab, staging.transform, worldPositionStays);
            foreach (var playable in instance.GetComponentsInChildren<MyPlayable>(true)) playable.MyPlayableCenter = center;
            Inject?.Invoke(instance);
            instance.transform.SetParent(parent, worldPositionStays);
            return instance;
        }
        public MyPlayable Play(GameObject prefab, GameObject source, GameObject target)
        {
            if (manager == null || disposed) throw new ObjectDisposedException(nameof(MainlineStoryPlayableScope));
            return manager.Play(prefab, source, target);
        }
        private void OnLowMemory() => lowMemory?.Invoke();
        private void Update() { if (!disposed) center?.Update(Time.deltaTime); }
        private void LateUpdate() { if (!disposed) center?.LateUpdate(); }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Application.lowMemory -= OnLowMemory;
            if (manager != null)
            {
                var slot = manager.PlayableSlot;
                manager.RemoveAllPlayable(true);
                center.RemoveAll();
                manager.ForceReleaseObjectPool();
                manager.Dispose(); manager = null;
                if (slot) Destroy(slot.gameObject);
            }
            if (staging) Destroy(staging);
            if (ReferenceEquals(StoryPlayableInstantiation.Resolve,resolver)) StoryPlayableInstantiation.Resolve = previousFactory;
            Inject = null;
            center = null;
        }
        private void OnDestroy() => Dispose();
    }
}
