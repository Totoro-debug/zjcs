using System;
using UnityEngine;
namespace Zjcs.Official.AppearancePreviewUI
{
    public sealed class OfficialAppearancePreviewAssets : ScriptableObject
    {
        public string manifest;
        public GameObject prefab;
        public TextAsset data, texts;
        public static OfficialAppearancePreviewAssets LoadDefault()
        {
            var value = Resources.Load<OfficialAppearancePreviewAssets>("HomeAirship/Rebate/OfficialAppearancePreviewAssets");
            if (!value || string.IsNullOrEmpty(value.manifest) || !value.prefab || !value.data || !value.texts)
                throw new InvalidOperationException("Bind the fixed-source original appearance preview assets.");
            return value;
        }
    }
}
