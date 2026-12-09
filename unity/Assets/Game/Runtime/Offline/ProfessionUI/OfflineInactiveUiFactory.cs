using System;
using UnityEngine;

namespace Zjcs.Offline.ProfessionUI
{
    // Shared scene-container boundary: bind every clone while inactive, then
    // expose it to the requested parent and lifecycle exactly once.
    public sealed class OfflineInactiveUiFactory : IDisposable
    {
        private readonly Action<GameObject> bind;
        public GameObject Staging { get; private set; }
        public OfflineInactiveUiFactory(Transform owner, string name, Action<GameObject> bind)
        {
            if (!owner) throw new ArgumentNullException(nameof(owner));
            this.bind = bind ?? throw new ArgumentNullException(nameof(bind));
            Staging = new GameObject(name, typeof(RectTransform));
            Staging.SetActive(false);
            Staging.transform.SetParent(owner, false);
        }
        public GameObject Create(GameObject prefab, Transform parent, bool world = false, bool reset = false, bool active = true)
        {
            if (!Staging) throw new ObjectDisposedException(nameof(OfflineInactiveUiFactory));
            if (!prefab) throw new ArgumentNullException(nameof(prefab));
            var root = UnityEngine.Object.Instantiate(prefab, Staging.transform, world);
            try {
                root.SetActive(false);
                bind(root);
                root.transform.SetParent(parent, world);
                if (reset) { root.transform.localPosition = Vector3.zero; root.transform.localRotation = Quaternion.identity; root.transform.localScale = Vector3.one; }
                root.SetActive(active);
                return root;
            }
            catch { UnityEngine.Object.Destroy(root); throw; }
        }
        public void Dispose()
        {
            if (Staging) UnityEngine.Object.Destroy(Staging);
            Staging = null;
        }
    }
}
