using System;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.EquipmentUI;

namespace Zjcs.Editor.EquipmentNative
{
    public static class EquipmentNativeAssetValidation
    {
        public static void Validate()
        {
            var compareRoot = Resources.Load<GameObject>("Equipment/UI/CharacterPanelEquipComparePanel");
            var detailRoot = Resources.Load<GameObject>("Equipment/UI/EquipDetailDialog");
            Require(compareRoot && detailRoot, "The original equipment windows are unavailable.");
            CheckHierarchy(compareRoot);
            CheckHierarchy(detailRoot);
            var compare = compareRoot.GetComponent<CharacterPanelEquipComparePanel>();
            Require(compare && compare.WearObj && compare.CompareObj && compare.WearBtn && compare.ReplaceBtn,
                "Original equipment compare branch/button bindings are incomplete.");
            CheckDetail(compare.WearEquipoDetail);
            CheckDetail(compare.OldEquipDetail);
            CheckDetail(compare.NewEquipDetail);
            CheckDetail(detailRoot.GetComponent<EquipDetailDialog>());
            bool hasWearTarget = false;
            foreach (var component in compareRoot.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if (!component || component.GetType().Name != "StoryNodeRegister") continue;
                var serialized = new SerializedObject(component);
                var iterator = serialized.GetIterator();
                while (iterator.Next(true))
                    if (iterator.propertyType == SerializedPropertyType.String
                        && iterator.stringValue == "EquipDetailDialog.WearSlotBtn") hasWearTarget = true;
            }
            Require(hasWearTarget, "The original wear-button story registration is missing.");
            Debug.Log("EQUIPMENT_NATIVE_IMPORT_PASSED: native prefab/component/managed-state references only; gameplay is validated through the owning equipment flow.");
        }

        private static void CheckDetail(EquipDetailDialog detail)
        {
            Require(detail && detail.ItemDetailDialog && detail.EquipPropPanel && detail.LevelText
                && detail.ScoreText && detail.EquipLockUI && detail.ShareItemBtn,
                "Original equipment detail references are incomplete.");
            var props = detail.EquipPropPanel;
            Require(props.EffectAgent && props.MainPropItem && props.SecPropItem && props.GemPropItemPrefab,
                "Original equipment property/pooled gem bindings are incomplete.");
            CheckHierarchy(props.GemPropItemPrefab.gameObject);
        }

        private static void CheckHierarchy(GameObject root)
        {
            foreach (var transform in root.GetComponentsInChildren<Transform>(true))
                Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(transform.gameObject) == 0,
                    "Original equipment hierarchy has a missing script: " + transform.name);
            foreach (var component in root.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if (!component) continue;
                var serialized = new SerializedObject(component);
                var iterator = serialized.GetIterator();
                while (iterator.Next(true))
                    if (iterator.propertyType == SerializedPropertyType.ManagedReference
                        && !string.IsNullOrEmpty(iterator.managedReferenceFullTypename))
                        Require(iterator.managedReferenceValue != null,
                            "Original managed equipment state is unresolved: " + iterator.propertyPath);
            }
        }
        private static void Require(bool value, string message)
        { if (!value) throw new InvalidOperationException(message); }
    }
}
