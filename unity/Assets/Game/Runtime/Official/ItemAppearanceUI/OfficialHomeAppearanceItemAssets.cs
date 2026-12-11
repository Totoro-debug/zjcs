using System;
using UnityEngine;

namespace Zjcs.Official.ItemAppearanceUI
{
    public sealed class OfficialHomeAppearanceItemAssets : ScriptableObject
    {
        [Serializable] public sealed class Sound { public uint eventId; public AudioClip clip; }
        public string manifest;
        public GameObject iconPrefab;
        public TextAsset data, texts;
        public Sound[] sounds;
        public static OfficialHomeAppearanceItemAssets LoadDefault()
        {
            var value = Resources.Load<OfficialHomeAppearanceItemAssets>("HomeAirship/Rebate/OfficialHomeAppearanceItemAssets");
            if (!value || string.IsNullOrEmpty(value.manifest) || !value.iconPrefab || !value.data || !value.texts || value.sounds == null)
                throw new InvalidOperationException("Bind the fixed-source original appearance item assets.");
            return value;
        }
    }
}
