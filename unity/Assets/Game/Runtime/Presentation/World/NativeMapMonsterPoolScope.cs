using System;
using System.Collections.Generic;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.MapMonsterPooling;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayableManager;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.World
{
    // Scene ownership of the original pool and its shared appearance requests.
    // The owning map supplies its real low-memory policy and scheduler, ticks
    // this scope, releases entity loaders, then disposes the scope on exit.
    public sealed class NativeMapMonsterPoolScope : IDisposable, IMapMonsterPoolServices, IStoryPlayableInstanceFactory
    {
        readonly AppearanceAssetManager materials;
        readonly Dictionary<GameObject, NativeSpinePrefabAssets> prefabs = new Dictionary<GameObject, NativeSpinePrefabAssets>();
        readonly Dictionary<NativeSpinePrefabAssets, NativeSpineAppearanceBindings> appearances = new Dictionary<NativeSpinePrefabAssets, NativeSpineAppearanceBindings>();
        readonly HashSet<PrefabLease> requests = new HashSet<PrefabLease>();
        readonly List<GameObject> instances = new List<GameObject>();
        readonly Func<Transform, IStoryPlayableInstanceFactory> previous, resolver;
        bool disposed;
        public Transform MapRoot { get; }
        public bool IsMapForbidLowMemoryDeal { get; }
        public MapMonsterLoadHandler Handler { get; }
        public int OpenPrefabHandles => requests.Count;

        public NativeMapMonsterPoolScope(Transform mapRoot, IEntityPoolScheduler scheduler, bool forbidLowMemoryDeal)
        {
            MapRoot = mapRoot ? mapRoot : throw new ArgumentNullException(nameof(mapRoot));
            IsMapForbidLowMemoryDeal = forbidLowMemoryDeal;
            var config = Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config");
            if (!config) throw new InvalidOperationException("The original appearance manager configuration is missing.");
            materials = new AppearanceAssetManager(config, OfflineProfessionApplicationEvents.SubscribeLowMemory);
            previous = StoryPlayableInstantiation.Resolve; resolver = Resolve;
            try
            {
                Handler = new MapMonsterLoadHandler(this, scheduler ?? throw new ArgumentNullException(nameof(scheduler)));
                Handler.Initialize();
                StoryPlayableInstantiation.Resolve = resolver;
            }
            catch { Handler?.Dispose(); materials.Dispose(); throw; }
        }

        IStoryPlayableInstanceFactory Resolve(Transform scope) => !disposed && Handler.PoolRoot && scope &&
            (scope == Handler.PoolRoot || scope.IsChildOf(Handler.PoolRoot)) ? this : previous?.Invoke(scope);

        public IDisposable SubscribeLowMemory(Action callback) => OfflineProfessionApplicationEvents.SubscribeLowMemory(callback);

        public MapMonsterPrefabOperation LoadMonsterPrefab(int monsterId)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeMapMonsterPoolScope));
            // The producer resolves this entry through the current MonsterInfo
            // and original AppearanceAddressUtils TempEntityId selection.
            var assets = Resources.Load<NativeSpinePrefabAssets>("World/Monsters/" + monsterId);
            GameObject prefab = null;
            if (assets)
            {
                if (!assets.Prefab || !assets.Appearance) throw new InvalidOperationException("Incomplete native monster binding: " + monsterId);
                prefab = assets.Prefab; prefabs[prefab] = assets;
                if (!appearances.ContainsKey(assets)) appearances.Add(assets, new NativeSpineAppearanceBindings(assets.Appearance, materials));
            }
            var lease = new PrefabLease(prefab, released => requests.Remove(released));
            requests.Add(lease); return lease;
        }

        GameObject IStoryPlayableInstanceFactory.Instantiate(GameObject prefab, Transform parent, bool worldPositionStays)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeMapMonsterPoolScope));
            if (worldPositionStays) throw new InvalidOperationException("The original map model pool uses local prefab transforms.");
            GameObject instance;
            if (prefabs.TryGetValue(prefab, out var assets))
                instance = NativeMapModelLease.InstantiateBound(assets, parent, appearances[assets]);
            else
            {
                // A shadow supplied by the original entity loader retains its
                // serialized follower and renderer; the loader binds its target.
                var staging = new GameObject("Inactive native shadow binding"); staging.SetActive(false);
                staging.transform.SetParent(MapRoot, false);
                try
                {
                    instance = Object.Instantiate(prefab, staging.transform, false);
                    bool active = instance.activeSelf; instance.SetActive(false);
                    instance.transform.SetParent(parent, false); instance.SetActive(active);
                }
                finally { Object.Destroy(staging); }
            }
            instances.Add(instance); return instance;
        }

        public void Tick() { if (!disposed) materials.Update(); }

        public void Dispose()
        {
            if (disposed) return; disposed = true;
            Handler.Dispose();
            if (ReferenceEquals(StoryPlayableInstantiation.Resolve, resolver)) StoryPlayableInstantiation.Resolve = previous;
            foreach (var instance in instances) if (instance) { instance.SetActive(false); Object.Destroy(instance); }
            instances.Clear();
            if (Handler.PoolRoot) Object.Destroy(Handler.PoolRoot.gameObject);
            foreach (var request in new List<PrefabLease>(requests)) request.Dispose();
            ReleaseAppearanceAfterInstances().Forget();
        }

        async UniTask ReleaseAppearanceAfterInstances()
        {
            await UniTask.NextFrame();
            foreach (var appearance in appearances.Values) appearance.Dispose();
            appearances.Clear(); prefabs.Clear(); materials.Dispose();
        }

        sealed class PrefabLease : MapMonsterPrefabOperation
        {
            GameObject prefab; Action<PrefabLease> release;
            public PrefabLease(GameObject prefab, Action<PrefabLease> release) { this.prefab = prefab; this.release = release; }
            public override GameObject Result => prefab;
            public override void Dispose() { var callback = release; release = null; prefab = null; callback?.Invoke(this); }
        }
    }
}
