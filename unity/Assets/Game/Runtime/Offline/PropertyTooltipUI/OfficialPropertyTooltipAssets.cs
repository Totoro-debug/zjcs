using System;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.PropertyTooltipUI
{
    public sealed class OfficialPropertyTooltipAssets : ScriptableObject
    {
        public GameObject Entry, Blessing;
        public TextAsset Texts, Configuration;
        public OfflineProfessionImageCatalog Images;

        public static OfficialPropertyTooltipAssets LoadDefault()
        {
            var result = Resources.Load<OfficialPropertyTooltipAssets>("UI/PropertyTooltips/OfficialPropertyTooltipAssets");
            if (!result || !result.Entry || !result.Blessing || !result.Texts || !result.Images || !result.Configuration)
                throw new InvalidOperationException("Original property tooltip assets are unbound.");
            return result;
        }
    }
}
