using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

// Import checks use the recovered source receipt; they do not activate a window
// without its host services or claim rendered/interactive acceptance.
public static class HomeDecorationNativeValidation
{
    [Serializable] sealed class Stage { public Prefab[] prefabs; public Output[] outputs; }
    [Serializable] sealed class Prefab { public string name, guid; public long root_id; public int game_objects, components; public Reference[] references; }
    [Serializable] sealed class Reference { public long component_id, file_id; public string property_path, guid; }
    [Serializable] sealed class Output { public string path; public Payload staged; }
    [Serializable] sealed class Payload { public string path, sha256; }
    static int checks, references, clips;
    static void Require(bool value, string message)
    {
        if (!value) throw new InvalidDataException(message);
        checks++;
    }
    public static void Run()
    {
        try {
            string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
            Require(!string.IsNullOrEmpty(project) && Path.GetFullPath(Application.dataPath).Equals(
                Path.Combine(Path.GetFullPath(project), "Assets"), StringComparison.OrdinalIgnoreCase),
                "Use the owning independent validation project");
            var stage = JsonUtility.FromJson<Stage>(File.ReadAllText(
                Environment.GetEnvironmentVariable("ZJCS_DECORATION_NATIVE_STAGE")));
            Require(stage.prefabs.Length == 13 && stage.outputs.Length > 26, "All original decoration roots and dependencies are staged");
            foreach (var output in stage.outputs) {
                Require(output.path.StartsWith("unity/Assets/", StringComparison.Ordinal), "Stage stays in Unity assets");
                string local = Path.Combine(project, output.path.Substring("unity/".Length));
                using (var sha = SHA256.Create()) {
                    string hash = BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(local))).Replace("-", "").ToLowerInvariant();
                    Require(hash == output.staged.sha256, "Imported source bytes changed: " + output.path);
                }
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            foreach (var expected in stage.prefabs) {
                string path = "Assets/Game/Resources/Home/Decoration/UI/" + expected.name + ".prefab";
                var root = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                Require(root != null && AssetDatabase.AssetPathToGUID(path) == expected.guid, "Original prefab imports: " + expected.name);
                Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(root, out string guid, out long id) &&
                    guid == expected.guid && id == expected.root_id, "Original root local ID survives: " + expected.name);
                var transforms = root.GetComponentsInChildren<Transform>(true);
                var components = root.GetComponentsInChildren<Component>(true);
                var componentIds = new Dictionary<long, Component>();
                Require(transforms.Length == expected.game_objects && components.Length == expected.components,
                    "Complete original hierarchy survives: " + expected.name);
                foreach (var transform in transforms)
                    Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(transform.gameObject) == 0,
                        "No missing component: " + expected.name + "/" + transform.name);
                foreach (var component in components) {
                    Require(component != null, "No missing serialized component: " + expected.name);
                    Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(component, out string _, out long componentId),
                        "Component local ID survives: " + expected.name);
                    componentIds.Add(componentId, component);
                    using (var serialized = new SerializedObject(component)) {
                        var property = serialized.GetIterator();
                        while (property.Next(true)) {
                            if (property.propertyType == SerializedPropertyType.ManagedReference)
                                Require(property.managedReferenceId == -2 || property.managedReferenceValue != null,
                                    "Missing original managed state config: " + expected.name + "/" + property.propertyPath);
                            if (property.propertyType != SerializedPropertyType.ObjectReference) continue;
                            Require(property.objectReferenceInstanceIDValue == 0 || property.objectReferenceValue != null,
                                "Unresolved original reference: " + expected.name + "/" + component.name + "/" + property.propertyPath);
                            if (property.objectReferenceValue != null) references++;
                        }
                    }
                }
                foreach (var authored in expected.references) {
                    using (var serialized = new SerializedObject(componentIds[authored.component_id])) {
                        var property = serialized.FindProperty(authored.property_path);
                        Require(property != null && property.propertyType == SerializedPropertyType.ObjectReference &&
                            property.objectReferenceValue != null,
                            "Authored non-null reference was dropped: " + expected.name + "/" + authored.component_id + "/" + authored.property_path);
                        if (authored.guid != null && authored.guid.StartsWith("0000000000000000", StringComparison.Ordinal)) continue;
                        Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(property.objectReferenceValue, out string actualGuid, out long actualId)
                            && actualId == authored.file_id && actualGuid == (string.IsNullOrEmpty(authored.guid) ? expected.guid : authored.guid),
                            "Authored reference points at a different object: " + expected.name + "/" + authored.component_id + "/" + authored.property_path);
                    }
                }
                foreach (string dependency in AssetDatabase.GetDependencies(path, true)) {
                    Require(AssetDatabase.LoadMainAssetAtPath(dependency) != null, "Dependency fails to import: " + dependency);
                    var controller = AssetDatabase.LoadAssetAtPath<AnimatorController>(dependency);
                    if (!controller) continue;
                    foreach (var clip in controller.animationClips) {
                        Require(clip != null, "Original animator clip fails to import: " + dependency);
                        clips++;
                    }
                }
                Debug.Log("NATIVE_PREFAB_IMPORTED: " + expected.name + " objects=" + transforms.Length + " components=" + components.Length);
            }
            Require(references > 0 && clips > 0, "Original references and animations are imported");
            Debug.Log("HOME_DECORATION_NATIVE_CHECKS=" + checks + " REFERENCES=" + references + " CLIPS=" + clips);
            Debug.Log("HOME_DECORATION_NATIVE_PASSED");
            EditorApplication.Exit(0);
        } catch (Exception error) {
            Debug.LogException(error);
            EditorApplication.Exit(1);
        }
    }
}
