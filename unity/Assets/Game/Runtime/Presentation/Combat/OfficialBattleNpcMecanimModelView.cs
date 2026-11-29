using System;
using System.Collections.Generic;
using Spine.Unity;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Combat.Official;
using Zjcs.Official.BattleMaterialPlayables;
using AnimationController = Zjcs.Official.StoryAnimation.AnimationController;

namespace Zjcs.Presentation.Combat
{
    // NPCs with original player-like Mecanim skeletons use the same native skill
    // and movement hosts as partners. The source catalog supplies every binding.
    public sealed class OfficialBattleNpcMecanimModelView : IOfficialBattleNativeModel, IOfficialBattleAnimatorMovementModel
    {
        [Serializable] private sealed class Number { public string name; public float value; }
        [Serializable] private sealed class Tint { public string name; public Color value; }
        [Serializable] private sealed class Settings
        {
            public string renderer, mecanim;
            public bool InitOnAwake, CreateOverrideController, NotCreateGraph, mResetAnimatorInitedOnDisable;
            public int sortingLayerId, sortingOrder, renderQueue, castShadows;
            public bool receiveShadows;
            public string[] keywords;
            public Number[] floats;
            public Tint[] colors;
        }
        private readonly GameObject root;
        private readonly SkeletonMecanim skeleton;
        private readonly AnimationController controller;
        private readonly RuntimeAnimatorController originalController;
        private readonly OfficialBattleAnimatorPlayback movement;
        private readonly List<Material> materials = new List<Material>();
        private readonly OfficialBattleUnitSorting sorting;
        private bool disposed, dead;
        public Transform Transform => root.transform;
        public Transform ModelTransform => skeleton.transform;
        public Animator Animator { get; }
        public bool IsAnimationFinished => false;

        public static bool HasBinding(int npcId)
        {
            var catalog = OfficialBattleNpcMecanimCatalog.Load();
            return catalog && catalog.Find(npcId) != null;
        }

        public static OfficialBattleNpcMecanimModelView TryCreate(FightBattleUnitState state,
            OfficialBattleModelCatalog models, Transform parent)
        {
            if (state.NpcClassId <= 0) return null;
            var catalog = OfficialBattleNpcMecanimCatalog.Load();
            var entry = catalog ? catalog.Find(state.NpcClassId) : null;
            if (entry == null) return null;
            if (entry.EntityId != state.RoleEntityId && state.RoleEntityId != 0)
                throw new InvalidOperationException("Original NPC entity identity differs.");
            return new OfficialBattleNpcMecanimModelView(state, models, parent, catalog, entry);
        }

        private OfficialBattleNpcMecanimModelView(FightBattleUnitState state, OfficialBattleModelCatalog models,
            Transform parent, OfficialBattleNpcMecanimCatalog catalog, OfficialBattleNpcMecanimCatalog.Entry entry)
        {
            var binding = models.Find(models.ResolveModelKey(state))
                ?? throw new InvalidOperationException("Original NPC skeleton is unbound.");
            var settings = JsonUtility.FromJson<Settings>(entry.Settings.text);
            root = new GameObject("BattleUnit_" + state.Id);
            root.SetActive(false); root.transform.SetParent(parent, false);
            try
            {
                Transform node = root.transform;
                for (int index = 0; index < binding.modelTransforms.Length; index++)
                {
                    var source = binding.modelTransforms[index];
                    if (index > 0) { var child = new GameObject(source.name); child.transform.SetParent(node, false); node = child.transform; }
                    node.localPosition = source.position; node.localRotation = source.rotation; node.localScale = source.scale;
                }
                if (root.transform.Find(settings.renderer) != node)
                    throw new InvalidOperationException("Original NPC model hierarchy differs.");
                Animator = node.gameObject.AddComponent<Animator>();
                originalController = entry.Controller;
                Animator.runtimeAnimatorController = originalController;
                Animator.cullingMode = AnimatorCullingMode.AlwaysAnimate; Animator.enabled = false;
                skeleton = node.gameObject.AddComponent<SkeletonMecanim>();
                JsonUtility.FromJsonOverwrite(settings.mecanim, skeleton);
                skeleton.skeletonDataAsset = entry.Skeleton;
                skeleton.UpdateTiming = UpdateTiming.ManualUpdate;
                skeleton.Initialize(true);
                binding.ApplySkinCombination(skeleton.Skeleton);
                foreach (var atlas in entry.Skeleton.atlasAssets)
                    foreach (var source in atlas.Materials)
                    {
                        var material = new Material(catalog.Shader) { name = source.name, mainTexture = source.mainTexture };
                        material.shaderKeywords = settings.keywords;
                        material.renderQueue = settings.renderQueue;
                        foreach (var number in settings.floats) material.SetFloat(number.name, number.value);
                        foreach (var tint in settings.colors) material.SetColor(tint.name, tint.value);
                        skeleton.CustomMaterialOverride.Add(source, material); materials.Add(material);
                    }
                var renderer = node.GetComponent<MeshRenderer>();
                renderer.sortingLayerID = settings.sortingLayerId; renderer.sortingOrder = settings.sortingOrder;
                renderer.shadowCastingMode = (ShadowCastingMode)settings.castShadows; renderer.receiveShadows = settings.receiveShadows;
                var property = root.AddComponent<MeshMaterialProperty>();
                property.MeshRenderer = renderer;
                controller = root.AddComponent<AnimationController>();
                controller.myAnimator = Animator;
                controller.InitOnAwake = settings.InitOnAwake;
                controller.CreateOverrideController = settings.CreateOverrideController;
                controller.NotCreateGraph = settings.NotCreateGraph;
                JsonUtility.FromJsonOverwrite(JsonUtility.ToJson(settings), controller);
                root.SetActive(true);
                if (!controller.myInited) throw new InvalidOperationException("Original NPC application controller did not initialize.");
                // Appearance loading completes after Awake. Build the first skinned mesh before visibility can resume updates.
                skeleton.UpdateMode = UpdateMode.FullUpdate;
                Animator.Rebind(); Animator.Update(0); skeleton.Update(0); skeleton.LateUpdate();
                sorting = OfficialBattleSceneBindings.BindModel(root.transform, entry.EntityId);
                movement = new OfficialBattleAnimatorPlayback(Animator, root.transform, controller);
            }
            catch { Dispose(); throw; }
        }

        public bool HasAnimation(string name) => name == "idle_01" || name == "die_01";
        public bool Play(string name, bool loop, bool restart = false)
        {
            if (!HasAnimation(name)) return false;
            bool nextDead = name == "die_01";
            if (nextDead != dead) controller.SetBool(GetHashCode(), Animator.StringToHash("die"), nextDead, false);
            dead = nextDead;
            return true;
        }
        public bool Supports(OfficialBattleSkillPlayableCue cue) => OfficialBattleAnimatorPlayback.Supports(Animator, cue);
        public void PlayMovement(OfficialBattleSkillPlayableCue cue, float duration) => movement.Play(cue, null, duration);
        public void Tick(float deltaTime)
        {
            if (disposed) return;
            movement.Tick(deltaTime); Animator.Update(deltaTime); skeleton.Update(deltaTime);
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            movement?.Dispose(); sorting?.Dispose();
            foreach (var material in materials) UnityEngine.Object.Destroy(material);
            if (controller && controller.RuntimeAnimatorController is AnimatorOverrideController owned && owned != originalController)
                UnityEngine.Object.Destroy(owned);
            if (root) UnityEngine.Object.Destroy(root);
        }
    }
}
