using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MainlandUI
{
    public sealed class DebugUIHandler : MonoBehaviour
    {
        [Serializable] private sealed class AssetGuidProxy { public string mAssetGuid; }
        [Serializable] private struct AssetGuidAndSlotProxy
        {
            [field: SerializeField] public AssetGuidProxy AssetGuidProxy { get; private set; }
            [field: SerializeField] public Transform Slot { get; private set; }
            public bool IsValid => AssetGuidProxy != null && !string.IsNullOrEmpty(AssetGuidProxy.mAssetGuid);
        }
        public bool IsForceHiden;
        [SerializeField] private List<AssetGuidAndSlotProxy> mAssetGuidAndSlotProxies;
        private bool mIsShow;
        public IMainlandAuxiliaryServices Services { get; set; }
        private void Awake()
        {
            mIsShow = !IsForceHiden && Services.PlayerAvailable && Services.Gm;
            if (mIsShow) { mIsShow = false; Services.CheckGm(OnComplete); }
        }
        private void OnComplete(bool isGm)
        {
            mIsShow = isGm; if (!mIsShow) return;
            foreach (var item in mAssetGuidAndSlotProxies)
                if (item.IsValid) Services.InstantiateByGuid(item.AssetGuidProxy.mAssetGuid, item.Slot);
        }
    }
}
