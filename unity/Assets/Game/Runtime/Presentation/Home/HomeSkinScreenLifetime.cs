using UnityEngine;

namespace Zjcs.Presentation.Home
{
    public sealed class HomeSkinScreenLifetime : MonoBehaviour
    {
        internal HomeSkinScreenController Owner;
        void Update() => Owner?.Tick();
        void OnDestroy() => Owner?.Dispose();
    }
}
