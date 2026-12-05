using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.PartnersUI
{
    // Bridges the already migrated native sequence controller to current player
    // skeletons. The same sequence/ordered-physics module also serves NPC art.
    public sealed class OfflineNativePlayerSequenceBindings : IDisposable
    {
        readonly ProfessionNativeSceneAppearanceResources resources;
        readonly Dictionary<ProfessionNativeUiGraphic, NativeUiAnimationPose> poses = new();
        readonly Dictionary<ProfessionNativeUiGraphic, Graphic> graphics = new();
        bool disposed;

        public OfflineNativePlayerSequenceBindings(ProfessionNativeSceneAppearanceResources resources)
        { this.resources = resources ? resources : throw new ArgumentNullException(nameof(resources)); }

        public IProfessionNativeUiPoseSource CreatePose(ProfessionNativeUiGraphic graphic, ProfessionNativeSceneCharacterAsset asset)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineNativePlayerSequenceBindings));
            if (poses.TryGetValue(graphic, out var previous)) previous.Dispose();
            var pose = new NativeUiAnimationPose(asset, graphic,
                (page, blend) => blend == 0 ? graphic.material : blend == 1 ? graphic.additiveMaterial
                    : blend == 2 ? graphic.multiplyMaterial : blend == 3 ? graphic.screenMaterial
                    : throw new NotSupportedException("Original player UI blend mode is unbound: " + blend),
                page => resources.MaterialForPage(asset, page).mainTexture);
            poses[graphic] = pose;
            return pose;
        }

        public void BindTree(GameObject root)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineNativePlayerSequenceBindings));
            if (!root || root.activeInHierarchy) throw new InvalidOperationException("Bind inactive original player sequence components before activation.");
            foreach (var sequence in root.GetComponentsInChildren<SkeletonGraphicAnimSequence>(true))
                sequence.Configure(Resolve);
        }

        IPartnerSequenceGraphic Resolve(Component component)
        {
            var graphic = component as ProfessionNativeUiGraphic;
            if (!graphic) throw new ArgumentException("Bind the selected current original player graphic.", nameof(component));
            if (!graphics.TryGetValue(graphic, out var value)) {
                value = new Graphic(this, graphic); graphics.Add(graphic, value);
            }
            return value;
        }

        sealed class Graphic : IPartnerSequenceGraphic, IDisposable
        {
            readonly OfflineNativePlayerSequenceBindings owner;
            readonly ProfessionNativeUiGraphic graphic;
            NativeUiAnimationPose Pose => owner.poses.TryGetValue(graphic, out var pose) ? pose : null;
            internal Graphic(OfflineNativePlayerSequenceBindings owner, ProfessionNativeUiGraphic graphic)
            { this.owner = owner; this.graphic = graphic; graphic.OnAnimationRebuild += Rebuilt; }
            public IPartnerSequenceAnimationState AnimationState => Pose?.AnimationState;
            public IPartnerSequenceSkeleton Skeleton => Pose?.Skeleton;
            public event Action<IPartnerSequenceGraphic> OnAnimationRebuild;
            public IPartnerSequenceAnimation GetOrLoadAnimation(string name) => Pose?.GetOrLoadAnimation(name);
            public void UpdateAnimation() => graphic.ApplyAnimation();
            void Rebuilt(IProfessionFollowerAnimation _) => OnAnimationRebuild?.Invoke(this);
            public void Dispose() { if (graphic) graphic.OnAnimationRebuild -= Rebuilt; }
        }

        public void Dispose()
        {
            if (disposed) return; disposed = true;
            foreach (var graphic in graphics.Values) graphic.Dispose(); graphics.Clear();
            foreach (var pose in poses.Values) pose.Dispose(); poses.Clear();
        }
    }
}
