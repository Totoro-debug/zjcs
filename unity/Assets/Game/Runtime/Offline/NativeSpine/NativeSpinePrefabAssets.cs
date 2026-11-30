using UnityEngine;

namespace Zjcs.Offline.NativeSpine
{
    // Local lookup for an original native prefab and its appearance resources.
    public sealed class NativeSpinePrefabAssets : ScriptableObject
    {
        public GameObject Prefab;
        public NativeSpineAppearanceCatalog Appearance;
    }
}
