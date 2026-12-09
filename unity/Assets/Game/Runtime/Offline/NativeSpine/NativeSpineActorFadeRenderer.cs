using Spine.Unity;
using UnityEngine;
using Zjcs.Official.StorySourceFade;

namespace Zjcs.Offline.NativeSpine
{
    // The original fading class owns timing and color order. This boundary
    // forwards its color operations to the actual current SDK skeleton.
    public sealed class NativeSpineActorFadeRenderer : NativeActorFadeRenderer
    {
        [SerializeField] private SkeletonRenderer source;
        private NativeActorFadeColor color;
        public override NativeActorFadeColor Skeleton => source && source.Skeleton != null
            ? color ??= new SkeletonColor(source) : null;

        private sealed class SkeletonColor : NativeActorFadeColor
        {
            private readonly SkeletonRenderer source;
            public SkeletonColor(SkeletonRenderer source) => this.source = source;
            public override float R { get => source.Skeleton.R; set => source.Skeleton.R = value; }
            public override float G { get => source.Skeleton.G; set => source.Skeleton.G = value; }
            public override float B { get => source.Skeleton.B; set => source.Skeleton.B = value; }
            public override float A { get => source.Skeleton.A; set => source.Skeleton.A = value; }
        }
    }
}
