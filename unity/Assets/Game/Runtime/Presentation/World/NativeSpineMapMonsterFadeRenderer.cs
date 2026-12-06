using System;
using Spine.Unity;
using UnityEngine;
using Zjcs.Official.StorySourceFade;

namespace Zjcs.Presentation.World
{
    // Connect the shared original sprite-fade component to the actual SDK skeleton.
    public sealed class NativeSpineMapMonsterFadeRenderer : NativeActorFadeRenderer
    {
        private SkeletonRenderer renderer;
        private ColorView color;
        public override NativeActorFadeColor Skeleton => renderer && renderer.Skeleton != null ? color : null;

        public static NativeActorFadeRenderer Bind(SkeletonRenderer target)
        {
            if (!target) throw new ArgumentNullException(nameof(target));
            var adapter = target.GetComponent<NativeSpineMapMonsterFadeRenderer>();
            if (!adapter) adapter = target.gameObject.AddComponent<NativeSpineMapMonsterFadeRenderer>();
            adapter.renderer = target;
            adapter.color ??= new ColorView(adapter);
            return adapter;
        }

        private sealed class ColorView : NativeActorFadeColor
        {
            private readonly NativeSpineMapMonsterFadeRenderer owner;
            public ColorView(NativeSpineMapMonsterFadeRenderer owner) => this.owner = owner;
            public override float R { get => owner.renderer.Skeleton.R; set => owner.renderer.Skeleton.R = value; }
            public override float G { get => owner.renderer.Skeleton.G; set => owner.renderer.Skeleton.G = value; }
            public override float B { get => owner.renderer.Skeleton.B; set => owner.renderer.Skeleton.B = value; }
            public override float A { get => owner.renderer.Skeleton.A; set => owner.renderer.Skeleton.A = value; }
        }
    }
}
