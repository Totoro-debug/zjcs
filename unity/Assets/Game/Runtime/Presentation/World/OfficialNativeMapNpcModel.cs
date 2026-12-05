using System;
using Cysharp.Threading.Tasks;
using Spine.Unity;
using UnityEngine;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.World
{
    // Mount the authored model subtree, including its shadow and native
    // skeleton/appearance controllers, within the existing map entity owner.
    public sealed class OfficialNativeMapNpcModel : MonoBehaviour
    {
        GameObject modelRoot;
        AppearanceAssetManager materials;
        NativeSpineAppearanceBindings appearance;
        Animator animator;
        SkeletonMecanim skeleton;
        NativeSpineAppearanceAdapter bridge;
        public bool IsReady => skeleton && skeleton.valid;

        public void Initialize(string resource)
        {
            if (modelRoot || appearance != null) throw new InvalidOperationException("Native NPC model already initialized.");
            var assets = Resources.Load<NativeSpinePrefabAssets>(resource);
            var source = assets && assets.Prefab ? assets.Prefab.transform.Find("Model") : null;
            if (!source || !assets.Appearance)
                throw new InvalidOperationException("The original map NPC model binding is missing: " + resource);
            var config = Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config");
            if (!config) throw new InvalidOperationException("The shared original appearance manager configuration is missing.");
            materials = new AppearanceAssetManager(config, OfflineProfessionApplicationEvents.SubscribeLowMemory);
            appearance = new NativeSpineAppearanceBindings(assets.Appearance, materials);
            // Configure before Awake/OnEnable, retaining every authored model
            // child, transform, controller and dependency.
            modelRoot = new GameObject("Native NPC model scope");
            modelRoot.transform.SetParent(transform, false); modelRoot.SetActive(false);
            var instance = Instantiate(source.gameObject, modelRoot.transform, false);
            instance.name = source.name;
            foreach (var lite in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(appearance);
            animator = instance.GetComponentInChildren<Animator>(true);
            skeleton = instance.GetComponentInChildren<SkeletonMecanim>(true);
            bridge = instance.GetComponentInChildren<NativeSpineAppearanceAdapter>(true);
            if (!animator || !skeleton || !bridge) throw new InvalidOperationException("Original NPC animation controllers are incomplete.");
            modelRoot.SetActive(true);
        }

        public void PlayAnimation(string name)
        {
            if (!animator || !animator.HasState(0, Animator.StringToHash(name)))
                throw new InvalidOperationException("Original NPC animator state is unavailable: " + name);
            animator.Play(name, 0, 0); animator.Update(0); bridge.UpdateAnimationAndMesh();
        }

        void Update() => materials?.Update();
        void OnDestroy()
        {
            if (modelRoot) { modelRoot.SetActive(false); Destroy(modelRoot); }
            ReleaseAfterModel(modelRoot).Forget();
        }
        async UniTask ReleaseAfterModel(GameObject owner)
        {
            while (owner) await UniTask.NextFrame();
            appearance?.Dispose(); appearance = null;
            materials?.Dispose(); materials = null;
        }
    }
}
