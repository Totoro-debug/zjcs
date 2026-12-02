using System;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.MainlandUI;

namespace Zjcs.Editor.MainlandUI
{
    public static class MainlandNativeAssetValidation
    {
        public static void Validate()
        {
            var catalog = MainlandNativeAssets.LoadDefault();
            if (!catalog.MainlandPanel.GetComponent<MainlandPanel>()) throw new InvalidOperationException("The original mainland panel controller is missing.");
            if (!catalog.MainlandPanel.GetComponentInChildren<WorldMapPanel>(true)) throw new InvalidOperationException("The original world-map owner is missing.");
            var first = catalog.PrefabByGuid("79a92947e8e0b174087a5ce4faf8588f");
            if (!first.GetComponent<WorldMapBase>() || first.GetComponentsInChildren<MapSelectPanelItem>(true).Length != 5)
                throw new InvalidOperationException("The original first-world island hierarchy is incomplete.");
            int prefabs = 0, components = 0;
            foreach (string root in new[] { "Assets/Game/Resources/Mainland", "Assets/Official/Mainland" })
                foreach (string assetGuid in AssetDatabase.FindAssets("t:Prefab", new[] { root }))
                {
                    string path = AssetDatabase.GUIDToAssetPath(assetGuid);
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                    if (!prefab) throw new InvalidOperationException("Native mainland prefab did not import: " + path);
                    prefabs++;
                    foreach (var component in prefab.GetComponentsInChildren<MonoBehaviour>(true))
                    {
                        if (!component) throw new InvalidOperationException("Missing native mainland component: " + path);
                        components++;
                        var serialized = new SerializedObject(component);
                        var property = serialized.GetIterator();
                        while (property.Next(true))
                        {
                            if (property.propertyType == SerializedPropertyType.ManagedReference && property.managedReferenceId >= 0
                                && string.IsNullOrEmpty(property.managedReferenceFullTypename))
                                throw new InvalidOperationException("Missing mainland managed-reference type: " + path + "/" + property.propertyPath);
                            if (property.propertyType == SerializedPropertyType.ObjectReference && !property.objectReferenceValue
                                && property.objectReferenceInstanceIDValue != 0)
                                throw new InvalidOperationException("Unresolved mainland object reference: " + path + "/" + property.propertyPath);
                        }
                    }
                }
            foreach (string assetGuid in AssetDatabase.FindAssets("t:Material", new[] { "Assets/Official/Mainland" }))
            {
                string path = AssetDatabase.GUIDToAssetPath(assetGuid);
                var material = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (!material || !material.shader || ShaderUtil.ShaderHasError(material.shader))
                    throw new InvalidOperationException("Original mainland material/shader failed to import: " + path);
            }
            foreach (string assetGuid in AssetDatabase.FindAssets("t:Mesh", new[] { "Assets/Official/Mainland" }))
            {
                string path = AssetDatabase.GUIDToAssetPath(assetGuid);
                var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                if (!mesh || mesh.vertexCount <= 0 || mesh.subMeshCount <= 0 || mesh.GetIndexCount(0) == 0)
                    throw new InvalidOperationException("Original mainland packed mesh did not decode on import: " + path);
            }
            Debug.Log("MAINLAND_NATIVE_IMPORT_PASSED prefabs=" + prefabs + " components=" + components
                + "; navigation and rendering require the owning Play Mode flow.");
        }
    }
}
