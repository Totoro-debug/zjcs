using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipmentIconAssets : ScriptableObject
    {
        [Serializable]
        public sealed class AttachmentAsset
        {
            public ItemIconAttachmentType Type;
            public string AssetGuid;
            public GameObject Prefab;
        }
        public string Manifest;
        public GameObject Equipment, MiniGem;
        public ItemIconConfig ItemConfig;
        public ItemIconAttachmentConfig Attachments;
        public AttachmentAsset[] AttachmentAssets;
        public static EquipmentIconAssets LoadDefault()
        {
            var value = Resources.Load<EquipmentIconAssets>("Equipment/EquipmentIconAssets");
            if (!value || string.IsNullOrEmpty(value.Manifest) || !value.Equipment || !value.MiniGem
                || !value.ItemConfig || !value.Attachments || value.AttachmentAssets == null
                || value.AttachmentAssets.Length == 0)
                throw new InvalidOperationException("Current original equipment icon assets are unbound.");
            return value;
        }
    }
}
