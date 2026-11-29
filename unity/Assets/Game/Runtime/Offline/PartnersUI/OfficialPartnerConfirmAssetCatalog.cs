using System;
using UnityEngine;

namespace Zjcs.Offline.PartnersUI
{
    public sealed class OfficialPartnerConfirmAssetCatalog : ScriptableObject
    {
        public const string ResourcePath = "UI/ConfirmDialog";
        [SerializeField] private GameObject prefab;
        [SerializeField] private TextAsset texts;
        public GameObject Prefab => prefab;
        public TextAsset Texts => texts;
        public static OfficialPartnerConfirmAssetCatalog LoadDefault()
        {
            var value = Resources.Load<OfficialPartnerConfirmAssetCatalog>("Partners/OfficialPartnerConfirmAssetCatalog");
            if (value == null || value.prefab == null || value.texts == null
                || value.prefab != Resources.Load<GameObject>(ResourcePath))
                throw new InvalidOperationException("Official partner confirm dialog resources are unbound.");
            return value;
        }
    }
}
