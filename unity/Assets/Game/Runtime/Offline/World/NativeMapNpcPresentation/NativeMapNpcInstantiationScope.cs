using System;
using UnityEngine;
using Zjcs.Official.StoryPlayableManager;

namespace Zjcs.Offline.World.NativeMapNpcPresentation
{
    // The original embedded entity pool resolves the owning scene container.
    // Route only this map's transforms and preserve other scene bindings.
    public sealed class NativeMapNpcInstantiationScope : IDisposable
    {
        private readonly Transform root;
        private readonly IStoryPlayableInstanceFactory factory;
        private readonly Func<Transform, IStoryPlayableInstanceFactory> previous, resolver;
        private bool disposed;
        public NativeMapNpcInstantiationScope(Transform root, IStoryPlayableInstanceFactory factory)
        {
            this.root = root ? root : throw new ArgumentNullException(nameof(root));
            this.factory = factory ?? throw new ArgumentNullException(nameof(factory));
            previous = StoryPlayableInstantiation.Resolve; resolver = Resolve;
            StoryPlayableInstantiation.Resolve = resolver;
        }
        private IStoryPlayableInstanceFactory Resolve(Transform scope) => !disposed && root && scope &&
            (scope == root || scope.IsChildOf(root)) ? factory : previous?.Invoke(scope);
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            if (ReferenceEquals(StoryPlayableInstantiation.Resolve, resolver)) StoryPlayableInstantiation.Resolve = previous;
        }
    }
}
