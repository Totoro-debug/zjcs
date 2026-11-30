using UnityEngine;

namespace Zjcs.Offline.HomeCamera
{
    [DefaultExecutionOrder(2)]
    public sealed class OfflineHomeCameraRigLifetime : MonoBehaviour
    {
        public OfflineHomeCameraRig Owner;
        void OnEnable() => Owner?.Activate();
        void OnDisable() => Owner?.Deactivate();
        void OnDestroy() { var owner = Owner; Owner = null; owner?.Dispose(); }
    }
}
