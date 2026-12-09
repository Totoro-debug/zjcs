using System;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.World
{
    // The instantiated original root can be borrowed by a map pool without
    // moving ownership of its texture/material requests to the entity view.
    public sealed class NativeMapModelLease : MonoBehaviour
    {
        private AppearanceAssetManager materials;
        public NativeSpineAppearanceBindings Appearance { get; private set; }
        private bool releasing;

        public static GameObject InstantiateActive(NativeSpinePrefabAssets assets, Transform parent, string subtree = null)
        {
            var config = Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config");
            if (!config) throw new InvalidOperationException("The shared original appearance manager configuration is missing.");
            var materials = new AppearanceAssetManager(config, OfflineProfessionApplicationEvents.SubscribeLowMemory);
            NativeSpineAppearanceBindings appearance = null;
            NativeMapModelLease lease = null;
            try
            {
                if (!assets || !assets.Appearance) throw new InvalidOperationException("The original native map model appearance binding is required.");
                appearance = new NativeSpineAppearanceBindings(assets.Appearance, materials);
                return InstantiateBound(assets, parent, appearance, subtree, instance => {
                    lease = instance.AddComponent<NativeMapModelLease>();
                    lease.materials = materials; lease.Appearance = appearance;
                });
            }
            catch
            {
                if (lease) lease.ReleaseAfterDestroy();
                else { appearance?.Dispose(); materials.Dispose(); }
                throw;
            }
        }

        // Map pools own the shared manager and bindings for their entire scene.
        // The same inactive binding path also serves independently owned NPCs.
        public static GameObject InstantiateBound(NativeSpinePrefabAssets assets, Transform parent,
            NativeSpineAppearanceBindings appearance, string subtree = null) => InstantiateBound(assets, parent, appearance, subtree, null);

        private static GameObject InstantiateBound(NativeSpinePrefabAssets assets, Transform parent,
            NativeSpineAppearanceBindings appearance, string subtree, Action<GameObject> beforeActivate)
        {
            Transform prefab = assets && assets.Prefab ? assets.Prefab.transform : null;
            Transform source = prefab;
            if (source && !string.IsNullOrEmpty(subtree)) source = source.Find(subtree);
            if (!source || appearance == null)
                throw new InvalidOperationException("The original native map model and appearance binding are required.");
            var staging = new GameObject("Inactive native model binding");
            staging.SetActive(false); staging.transform.SetParent(parent, false);
            GameObject instance = null;
            GameObject references = null;
            try
            {
                if (!string.IsNullOrEmpty(subtree))
                {
                    // Clone the authored owner first so links from the model to
                    // sibling UI, shadows and transforms resolve to scene objects.
                    references = Instantiate(prefab.gameObject, staging.transform, false);
                    references.name = prefab.name;
                    references.SetActive(false);
                    instance = references.transform.Find(subtree).gameObject;
                }
                else instance = Instantiate(source.gameObject, staging.transform, false);
                instance.name = source.name;
                instance.SetActive(false);
                foreach (var lite in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(appearance);
                beforeActivate?.Invoke(instance);
                instance.transform.SetParent(parent, false);
                if (references)
                {
                    references.transform.SetParent(parent, false);
                    // The inactive dependencies share the instance's lifetime,
                    // including never-activated pool entries.
                    references.transform.SetParent(instance.transform, true);
                }
                instance.SetActive(source.gameObject.activeSelf);
                return instance;
            }
            catch
            {
                if (instance) Destroy(instance);
                if (references && (!instance || !references.transform.IsChildOf(instance.transform))) Destroy(references);
                throw;
            }
            finally { Destroy(staging); }
        }

        private void Update() => materials?.Update();
        private void OnDestroy() => ReleaseAfterDestroy();

        // Owners that destroy a never-activated scope also call this explicitly:
        // Unity does not send OnDestroy to every never-active behaviour.
        public void ReleaseAfterDestroy()
        {
            if (releasing) return;
            releasing = true;
            ReleaseBindings().Forget();
        }
        private async UniTask ReleaseBindings()
        {
            await UniTask.NextFrame();
            // YooAssetTextureLoader is an original shared ScriptableObject. A
            // successor NPC may still use requests acquired by this binding,
            // even after this instance's renderers have returned their handles.
            // Keep that resource endpoint registered until the last actual user
            // releases it; destruction of one model does not end the shared load.
            while (Appearance != null && (Appearance.OpenAssetHandles != 0 || Appearance.OpenTextureHandles != 0))
                await UniTask.NextFrame();
            Appearance?.Dispose();
            materials?.Dispose(); materials = null;
        }
    }
}
