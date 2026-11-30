using System;
using System.Collections.Generic;
using Cysharp.Threading.Tasks;
using Newtonsoft.Json.Linq;
using Spine.Unity;
using UnityEngine;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    // HomeNpcBehaviour's model/forced-action boundary over the original prefab
    // and the same appearance, animation, clock and playable services as Home.
    public sealed class HomeNpcActorView : IDisposable
    {
        [Serializable] private sealed class PlayableBinding { public string Name, Resource; }
        [Serializable] private sealed class RuntimeData
        {
            public float NpcScale;
            public Vector3 ParentPosition, ParentScale;
            public Quaternion ParentRotation;
            public PlayableBinding[] Playables;
        }
        private readonly HomeSceneView scene;
        private readonly JObject source;
        private readonly Dictionary<string, GameObject> playablePrefabs = new Dictionary<string, GameObject>();
        private readonly HomeForcedStoryActionPlayer actions;
        private readonly RuntimeData runtime;
        private GameObject slot, actor;
        private Animator animator;
        private SkeletonMecanim skeleton;
        private NativeSpineAppearanceAdapter bridge;
        private AppearanceAssetManager materials;
        private NativeSpineAppearanceBindings appearance;
        private IDisposable animationClock;
        private MainlineStoryPlayableScope playables;
        private bool disposed;
        public int ClassId { get; }
        public Transform Transform => actor ? actor.transform : null;

        public HomeNpcActorView(HomeSceneView scene, int classId, Func<Animator, IDisposable> registerAnimator)
        {
            this.scene = scene ?? throw new ArgumentNullException(nameof(scene));
            if (registerAnimator == null) throw new ArgumentNullException(nameof(registerAnimator));
            ClassId = classId;
            source = HomeForcedStoryActionPlayer.LoadSource();
            var settings = Resources.Load<TextAsset>("Home/NativeNpc/actor-runtime");
            var assets = Resources.Load<NativeSpinePrefabAssets>("Home/NativeNpc/" + classId);
            if (!settings || !assets || !assets.Prefab || !assets.Appearance)
                throw new InvalidOperationException("Original Home NPC bindings are unavailable: " + classId);
            runtime = JsonUtility.FromJson<RuntimeData>(settings.text);
            if (runtime == null || runtime.NpcScale <= 0 || runtime.Playables == null)
                throw new InvalidOperationException("Original Home NPC environment bindings are incomplete.");
            try
            {
                var config = Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config");
                materials = new AppearanceAssetManager(config, OfflineProfessionApplicationEvents.SubscribeLowMemory);
                appearance = new NativeSpineAppearanceBindings(assets.Appearance, materials);
                slot = new GameObject("HomeNpcBehaviour");
                slot.transform.SetParent(scene.Root.transform, false);
                slot.transform.localPosition = runtime.ParentPosition;
                slot.transform.localRotation = runtime.ParentRotation;
                slot.transform.localScale = runtime.ParentScale;
                using (var factory = new HomeNativePrefabFactory(instance => {
                    foreach (var lite in instance.GetComponentsInChildren<AppearanceRendererLite>(true)) lite.Configure(appearance);
                })) actor = factory.Instantiate(assets.Prefab, slot.transform, false);
                // Original TryLoadNpc uses the two-argument Vector3 constructor.
                actor.transform.localScale = new Vector3(runtime.NpcScale, runtime.NpcScale, 0);
                animator = actor.GetComponentInChildren<Animator>();
                skeleton = actor.GetComponentInChildren<SkeletonMecanim>();
                bridge = actor.GetComponentInChildren<NativeSpineAppearanceAdapter>();
                if (!animator || !skeleton || !bridge)
                    throw new InvalidOperationException("The original Home NPC model has no native animation binding.");
                animator.keepAnimatorStateOnDisable = true;
                animationClock = registerAnimator(animator);
                var scope = new GameObject("Home NPC original playables");
                scope.transform.SetParent(scene.Root.transform, false);
                playables = scope.AddComponent<MainlineStoryPlayableScope>();
                playables.Initialize();
                actions = new HomeForcedStoryActionPlayer(source, Execute);
            }
            catch { Dispose(); throw; }
        }

        public void PlayStoryBehaviour(string behaviour)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomeNpcActorView));
            actions.Force("Npc", behaviour);
        }
        public void Tick(float unscaledDeltaTime)
        {
            if (disposed) return;
            materials.Update();
            actions.Tick(unscaledDeltaTime);
        }
        private void Execute(JObject command)
        {
            switch ((string)command["_type"])
            {
                case "ActionSnapToWorldPositionNode":
                    JToken value = command["WorldPosition"];
                    var position = new Vector3((float)value["x"], (float)value["y"], (float)value["z"]);
                    float deltaX = position.x - actor.transform.localPosition.x;
                    // Original HomeActorMoveRuntime.TrySnapToPos writes localPosition.
                    actor.transform.localPosition = position;
                    if (Mathf.Abs(deltaX) > .0001f) SetDirection(deltaX > 0);
                    break;
                case "ActionSetDirectionNode": SetDirection((int)command["Direction"] != 0); break;
                case "ActionApplyRenderPresetNode":
                    JToken preset = source["renderPresets"]?[(string)command["PresetId"]]
                        ?? throw new InvalidOperationException("Original Home NPC render preset is unavailable.");
                    string layer = (string)preset["SortingLayerName"];
                    int sourceLayer = (int?)source["sortingLayers"]?[layer]
                        ?? throw new InvalidOperationException("Original Home NPC sorting layer is unavailable: " + layer);
                    var renderer = skeleton.GetComponent<MeshRenderer>();
                    renderer.sortingLayerName = "Default";
                    renderer.sortingOrder = scene.GetNextSortingOrder(sourceLayer, (int)preset["SortingOrder"]);
                    break;
                case "ActionPlayAnimationNode":
                    animator.SetTrigger((string)command["Trigger"]);
                    animator.Update(0);
                    bridge.UpdateAnimationAndMesh();
                    break;
                case "ActionPlayableNode":
                    string name = (string)command["_playableName"];
                    if (!playablePrefabs.TryGetValue(name, out var prefab))
                    {
                        var binding = Array.Find(runtime.Playables, item => item.Name == name)
                            ?? throw new InvalidOperationException("Original Home NPC playable is unbound: " + name);
                        prefab = Resources.Load<GameObject>(binding.Resource);
                        if (!prefab) throw new InvalidOperationException("Original Home NPC playable is unavailable: " + name);
                        playablePrefabs.Add(name, prefab);
                    }
                    if (!playables.Play(prefab, actor, null))
                        throw new InvalidOperationException("Original Home NPC playable failed: " + name);
                    break;
                default: throw new NotSupportedException("Original Home NPC action is not bound: " + (string)command["_type"]);
            }
        }
        private void SetDirection(bool right)
        {
            Vector3 scale = actor.transform.localScale;
            scale.x = right ? Mathf.Abs(scale.x) : -Mathf.Abs(scale.x);
            actor.transform.localScale = scale;
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (playables) { playables.Dispose(); Object.Destroy(playables.gameObject); }
            animationClock?.Dispose();
            if (slot) { slot.SetActive(false); Object.Destroy(slot); }
            ReleaseAfterActor(slot).Forget();
        }
        private async UniTask ReleaseAfterActor(GameObject root)
        {
            while (root) await UniTask.NextFrame();
            appearance?.Dispose();
            materials?.Dispose();
        }
    }
}
