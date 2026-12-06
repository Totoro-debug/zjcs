using System;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal IDisposable SubscribeHomeGlobalPointerDown(Action<Vector2> callback)
            => (nativeSceneInput ?? throw new InvalidOperationException("The actual home input dispatcher is unavailable."))
                .SubscribeGlobalPointerDown(callback);
    }
}
