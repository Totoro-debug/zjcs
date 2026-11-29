using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ProfessionUI
{
    // Original HomePlayerSpineLightAtten, using the shared application renderer types.
    public sealed class ProfessionNativeHomeLightAttenuation : MonoBehaviour
    {
        public AppearanceRenderer AppearanceRenderer;
        public float LightAtten = .2f;

        private void OnEnable()
        {
            if (!AppearanceRenderer) return;
            AppearanceRenderer.OnGetUpdatedSharedMaterialsEvent += OnGetUpdatedSharedMaterials;
            AppearanceRenderer.PartHandler.OnSkinChanged.AddListener(OnSkinChanged);
            OnGetUpdatedSharedMaterials(AppearanceRenderer.IndependentMaterialDict.Values);
        }

        private void OnDisable()
        {
            if (!AppearanceRenderer) return;
            AppearanceRenderer.OnGetUpdatedSharedMaterialsEvent -= OnGetUpdatedSharedMaterials;
            AppearanceRenderer.PartHandler.OnSkinChanged.RemoveListener(OnSkinChanged);
        }

        private void OnGetUpdatedSharedMaterials(IEnumerable<Material> materials)
        {
            foreach (Material material in materials) material.SetFloat(AppearanceMaterialUtils.sLightAtten, LightAtten);
        }

        private void OnSkinChanged()
        {
            foreach (var item in AppearanceRenderer.PartHandler.LoadedSkeletonDict)
                if (item.Value.Part.SkeletonTarget.TryGetComponent<AppearanceRendererLite>(out var renderer))
                    foreach (Material material in renderer.GetIndependentMaterials())
                        material.SetFloat(AppearanceMaterialUtils.sLightAtten, LightAtten);
        }
    }
}
