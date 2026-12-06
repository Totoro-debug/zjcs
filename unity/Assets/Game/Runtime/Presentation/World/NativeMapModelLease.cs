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
            Transform source = assets && assets.Prefab ? assets.Prefab.transform : null;
            if (source && !string.IsNullOrEmpty(subtree)) source = source.Find(subtree);
            if (!source || !assets.Appearance)
                throw new InvalidOperationException("The original native map model and appearance binding are required.");
            var config = Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config");
            if (!config) throw new InvalidOperationException("The shared original appearance manager configuration is missing.");
            var staging = new GameObject("Inactive native model binding");
            staging.SetActive(false); staging.transform.SetParent(parent, false);
            GameObject instance = null;
            NativeMapModelLease lease = null;
            try
            {
                instance = Instantiate(source.gameObject, staging.transform, false);
                instance.name = source.name;
                instance.SetActive(false);
                lease = instance.AddComponent<NativeMapModelLease>();
                lease.materials = new AppearanceAssetManager(config, OfflineProfessionApplicationEvents.SubscribeLowMemory);
                lease.Appearance = new NativeSpineAppearanceBindings(assets.Appearance, lease.materials);
                foreach (var lite in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(lease.Appearance);
                instance.transform.SetParent(parent, false);
                instance.SetActive(true);
                return instance;
            }
            catch
            {
                if (instance) Destroy(instance);
                if (lease) lease.ReleaseAfterDestroy();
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
            Appearance?.Dispose();
            materials?.Dispose(); materials = null;
        }
    }
}
