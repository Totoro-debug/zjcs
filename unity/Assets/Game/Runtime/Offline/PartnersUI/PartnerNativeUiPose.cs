using System;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.PartnersUI
{
    // Existing partner API delegates to the common native UI animation module.
    public sealed class PartnerNativeUiPose : NativeUiAnimationPose
    {
        public PartnerNativeUiPose(PartnerNativeUiSkeletonAsset asset, ProfessionNativeUiGraphic graphic,
            Func<string, int, Material> material, Func<string, Texture> texture)
            : base(asset, graphic, material, texture) { }
    }
}
