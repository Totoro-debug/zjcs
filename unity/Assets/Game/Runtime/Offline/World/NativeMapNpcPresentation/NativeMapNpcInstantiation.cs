using System;
using UnityEngine;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapDisplays;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Offline.NativeSpine;

namespace Zjcs.Offline.World.NativeMapNpcPresentation
{
    // Prepare required map/appearance services before original Awake/OnEnable.
    // The original entity loader and display manager retain lifecycle ownership.
    public sealed class NativeMapNpcInstantiation : IEntityLoadInstantiation, IMapDisplayInstantiation, IStoryPlayableInstanceFactory
    {
        private readonly Transform staging;
        private readonly IServiceProvider services;
        private readonly IClientVisibilitySupporterFactory visibility;
        private readonly NativeSpineAppearanceBindings appearance;
        private readonly Action<MonoBehaviour> inject;
        private readonly Func<GameObject, NativeSpineAppearanceBindings> appearanceForPrefab;
        public NativeMapNpcInstantiation(Transform staging, IServiceProvider services,
            IClientVisibilitySupporterFactory visibility, NativeSpineAppearanceBindings appearance, Action<MonoBehaviour> inject,
            Func<GameObject, NativeSpineAppearanceBindings> appearanceForPrefab = null)
        {
            this.staging = staging ? staging : throw new ArgumentNullException(nameof(staging));
            if (staging.gameObject.activeInHierarchy || staging.position != Vector3.zero || staging.rotation != Quaternion.identity || staging.lossyScale != Vector3.one)
                throw new InvalidOperationException("Native NPC injection requires an inactive staging root at the identity transform.");
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            this.visibility = visibility ?? throw new ArgumentNullException(nameof(visibility));
            this.appearance = appearance ?? throw new ArgumentNullException(nameof(appearance));
            this.inject = inject ?? throw new ArgumentNullException(nameof(inject));
            this.appearanceForPrefab = appearanceForPrefab;
        }
        public GameObject Instantiate(GameObject prefab)
        {
            if (!prefab) throw new ArgumentNullException(nameof(prefab));
            var instance = UnityEngine.Object.Instantiate(prefab, staging, false);
            try
            {
                var selected = appearanceForPrefab?.Invoke(prefab) ?? appearance;
                foreach (var renderer in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) renderer.Configure(selected);
                foreach (var driver in instance.GetComponentsInChildren<ECViewDriver>(true))
                { driver.ServiceProvider = services; driver.ClientVisibilitySupporterFactory = visibility; }
                foreach (var component in instance.GetComponentsInChildren<MonoBehaviour>(true)) inject(component);
                return instance;
            }
            catch { UnityEngine.Object.Destroy(instance); throw; }
        }
        public GameObject Instantiate(GameObject prefab, Vector3 worldPosition, Quaternion rotation, Transform parent)
        {
            var instance = Instantiate(prefab); bool active = instance.activeSelf;
            instance.SetActive(false); instance.transform.SetParent(parent, false);
            instance.transform.SetPositionAndRotation(worldPosition, rotation); instance.SetActive(active);
            return instance;
        }
        public GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays)
        {
            var instance = Instantiate(prefab); bool active = instance.activeSelf;
            instance.SetActive(false); instance.transform.SetParent(parent, worldPositionStays); instance.SetActive(active);
            return instance;
        }
    }
}
