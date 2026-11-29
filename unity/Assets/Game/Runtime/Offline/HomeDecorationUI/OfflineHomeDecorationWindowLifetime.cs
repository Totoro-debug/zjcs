using UnityEngine;

namespace Zjcs.Offline.HomeDecorationUI
{
    public sealed class OfflineHomeDecorationWindowLifetime : MonoBehaviour
    {
        internal OfflineHomeDecorationWindow Owner;
        void LateUpdate() => Owner?.LateUpdate();
        void OnDestroy() { var owner = Owner; Owner = null; owner?.Dispose(); }
    }
}
