using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    public struct EffectPartEntry
    {
        private IProfessionAppearancePartAsset mHandle;
        public GameObject Go { get; }
        public System.Collections.Generic.List<string> SeparatorSlots { get; }

        public EffectPartEntry(GameObject go, IProfessionAppearancePartAsset handle,
            System.Collections.Generic.List<string> separatorSlots = null)
        {
            mHandle = handle;
            Go = go;
            SeparatorSlots = separatorSlots;
        }

        public void Release(bool tryUnloadAllAssets = false)
        {
            if (Go != null) Object.Destroy(Go);
            mHandle?.Release(tryUnloadAllAssets);
        }
    }
}
