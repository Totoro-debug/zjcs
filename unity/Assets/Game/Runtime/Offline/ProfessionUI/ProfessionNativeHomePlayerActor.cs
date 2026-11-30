using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using PlayerAppearance = Zjcs.Official.CombatAppearance.PlayerAnimatorAppearance;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.ProfessionUI
{
    // The original Home model reuses the formal player appearance and native pose renderer.
    // Its forced clips and controller wrapping retain HomePlayerBehaviour's own branches.
    public sealed class ProfessionNativeHomePlayerActor : IDisposable
    {
        private readonly ProfessionNativeHomePlayerAssets assets;
        private readonly Dictionary<string, AnimationClip> overrides = new Dictionary<string, AnimationClip>();
        private readonly HashSet<RuntimeAnimatorController> ownedControllers = new HashSet<RuntimeAnimatorController>();
        private readonly List<int> triggers = new List<int>();
        private RuntimeAnimatorController controller, original;
        private string pendingTrigger;
        private bool configured, disposed;
        public GameObject Root { get; private set; }
        public Animator Animator { get; private set; }
        public PlayerAppearance Appearance { get; private set; }
        public ProfessionNativeSceneRenderer Renderer { get; private set; }

        public ProfessionNativeHomePlayerActor(ProfessionNativeHomePlayerAssets assets, Transform parent,
            OfflineProfessionScenePlayerBindings bindings, long playerId)
        {
            if (!assets || !parent || bindings == null || playerId <= 0)
                throw new ArgumentException("Original Home model, services, parent and player identity are required.");
            this.assets = assets;
            var staging = new GameObject("HomePlayerBinding");
            staging.SetActive(false);
            try
            {
                Root = Object.Instantiate(assets.Prefab, staging.transform, false);
                if (bindings.BindHomeTree(Root, assets.Hierarchy, assets.LoadAnimator) != 1)
                    throw new InvalidOperationException("Bind exactly one original Home player.");
                configured = true;
                Appearance = Root.GetComponent<PlayerAppearance>();
                Animator = Root.GetComponent<Animator>();
                Renderer = Root.GetComponent<ProfessionNativeSceneRenderer>();
                original = Animator.runtimeAnimatorController;
                Appearance.OnAnimatorChanged += OnAnimatorChanged;
                var previous = ProfessionAppearanceSkinClipBindings.Current;
                try
                {
                    ProfessionAppearanceSkinClipBindings.Current = new OfflineProfessionSceneSkinClipBindings();
                    Root.transform.SetParent(parent, false);
                }
                finally { ProfessionAppearanceSkinClipBindings.Current = previous; }
                Appearance.Init(playerId);
                if (!Appearance.Inited) throw new InvalidOperationException("Original Home player appearance did not initialize.");
                foreach (var parameter in Animator.parameters)
                    if (parameter.type == AnimatorControllerParameterType.Trigger) triggers.Add(parameter.nameHash);
                Renderer.UpdateAnimationAndMesh();
            }
            catch { Dispose(); throw; }
            finally { Destroy(staging); }
        }

        private void OnAnimatorChanged()
        {
            RuntimeAnimatorController current = Animator.runtimeAnimatorController;
            if (controller == current) return;
            var wrapped = new AnimatorOverrideController(current) { name = current.name };
            foreach (var entry in overrides) wrapped[entry.Key] = entry.Value;
            controller = wrapped;
            ownedControllers.Add(wrapped);
            Animator.runtimeAnimatorController = wrapped;
        }

        public void PlayMotion(string name)
        {
            if (disposed) throw new ObjectDisposedException(nameof(ProfessionNativeHomePlayerActor));
            AnimationClip clip = assets.Motion(name);
            if (!TryPlayClip(clip)) throw new InvalidOperationException("The original Home animator is unavailable.");
        }

        public bool TryPlayClip(AnimationClip clip)
        {
            if (disposed) throw new ObjectDisposedException(nameof(ProfessionNativeHomePlayerActor));
            if (!Animator) return false;
            string key = clip.isLooping ? "HomeLoop" : "HomeOnce";
            overrides[key] = clip;
            ((AnimatorOverrideController)Animator.runtimeAnimatorController)[key] = clip;
            pendingTrigger = key;
            return true;
        }

        public bool TryPlayAnimation(string trigger)
        {
            if (disposed) throw new ObjectDisposedException(nameof(ProfessionNativeHomePlayerActor));
            if (!Animator) return false;
            pendingTrigger = trigger;
            return true;
        }

        public void FlushTrigger()
        {
            if (disposed || string.IsNullOrEmpty(pendingTrigger)) return;
            foreach (int trigger in triggers) Animator.ResetTrigger(trigger);
            Animator.SetTrigger(pendingTrigger);
            Animator.Update(0);
            Renderer.UpdateAnimationAndMesh();
            pendingTrigger = string.Empty;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (Root) Root.SetActive(false);
            if (Appearance) Appearance.OnAnimatorChanged -= OnAnimatorChanged;
            if (configured && Appearance) { Appearance.Clear(); Appearance.AppearanceCharacter.Release(true); }
            if (Renderer) Renderer.Release();
            if (Animator && ownedControllers.Contains(Animator.runtimeAnimatorController)) Animator.runtimeAnimatorController = original;
            foreach (var value in ownedControllers) Destroy(value);
            ownedControllers.Clear();
            if (Root) Destroy(Root);
            Root = null;
        }

        private static void Destroy(Object value)
        { if (!value) return; if (Application.isPlaying) Object.Destroy(value); else Object.DestroyImmediate(value); }
    }
}
