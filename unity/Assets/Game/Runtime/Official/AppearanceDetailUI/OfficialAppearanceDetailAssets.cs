using System;
using UnityEngine;
namespace Zjcs.Official.AppearanceDetailUI
{
    public sealed class OfficialAppearanceDetailAssets : ScriptableObject
    {
        public string manifest;
        public GameObject prefab;
        public TextAsset data, texts;
        public Material imageGray, textGray;
        public static OfficialAppearanceDetailAssets LoadDefault()
        {
            var value = Resources.Load<OfficialAppearanceDetailAssets>("HomeAirship/Rebate/OfficialAppearanceDetailAssets");
            if (!value || string.IsNullOrEmpty(value.manifest) || !value.prefab || !value.data || !value.texts || !value.imageGray || !value.textGray)
                throw new InvalidOperationException("Bind the fixed-source appearance detail assets.");
            return value;
        }
    }
}
