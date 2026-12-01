using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.ProfessionUI;
using Object = UnityEngine.Object;

// Imported-asset verification only. This does not stand in for profile-backed
// task interaction, submission, awards or Windows Player acceptance.
public static class HomeTaskWindowNativeValidation
{
    public static void Import()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_TASK_WINDOW_VALIDATION_ROOT"));
        string project = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_CART_PROJECT"));
        if (!File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.Combine(project, "Assets"))
            throw new InvalidOperationException("Owned isolated native-task project required.");
        var record = JObject.Parse(File.ReadAllText(Path.Combine(work, "import-source-manifest.json")));
        var (prefabCount, objectCount) = VerifyImportedAssets(record);
        var catalog = OfflineHomeTaskWindowAssets.LoadDefault();
        var panel = catalog.Prefab.GetComponent<TaskPanel>();
        Require(panel && panel.mUsusalySubPanel && panel.mDelegateTaskSubPanel && panel.mHonorTitleSubPanel
            && panel.mTabGroupGo && panel.mTabToggleGroup, "Original task panel/subpanel/tab references are incomplete.");
        foreach (var list in catalog.Prefab.GetComponentsInChildren<TaskPartialListForUsually>(true))
            Require(list.LoopScroll, "Original normal task scroll is unbound.");
        foreach (var list in catalog.Prefab.GetComponentsInChildren<TaskPartialListForDelegateTask>(true))
            Require(list.LoopScroll, "Original delegate task scroll is unbound.");
        Require(catalog.Text("task_panel_delegate_empty") != "task_panel_delegate_empty", "Original task language is unbound.");
        var loader = new OfflineProfessionImageResourceLoader(catalog.Resources);
        foreach (var row in record["runtime_resources"]["materials"])
            using (var material = loader.LoadAsset<Material>((string)row["asset"]["address"]))
                Require(material.Result && material.Result.shader, "Original task font material is unbound.");
        foreach (var row in ((JObject)record["runtime_resources"]["prefabs"]).Properties())
            using (var prefab = loader.LoadAssetByGuid<GameObject>((string)row.Value["asset"]["guid"]))
                Require(prefab.Result, "Original task effect prefab is unbound.");
        foreach (var row in ((JObject)record["audio"]).Properties())
        {
            string path = AssetDatabase.GUIDToAssetPath((string)row.Value["pointer"]["guid"]);
            var clip = AssetDatabase.LoadAssetAtPath<AudioClip>(path);
            Require(clip && clip.samples > 0 && clip.channels > 0, "Original task audio is unbound: " + path);
        }
        Debug.Log("HOME_TASK_WINDOW_NATIVE_IMPORT_PASSED: " + prefabCount + " original prefabs; " + objectCount
            + " original object identities; no missing scripts; native panel/list references, language and dynamic resources verified. Runtime ownership remains required.");
    }

    // Shared graph/object-identity verification for native task popup variants.
    public static (int prefabCount, int objectCount) VerifyImportedAssets(JObject record)
    {
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        foreach (var row in ((JObject)record["outputs"]).Properties())
        {
            if (row.Name.EndsWith(".meta", StringComparison.Ordinal)) continue;
            Require(row.Name.StartsWith("unity/Assets/", StringComparison.Ordinal), "Task resource escapes the asset tree.");
            Require(AssetDatabase.LoadMainAssetAtPath(row.Name.Substring("unity/".Length)),
                "Original task resource did not import: " + row.Name);
        }
        int prefabCount = 0, objectCount = 0;
        foreach (var row in ((JObject)record["prefabs"]).Properties())
        {
            var pointer = row.Value["pointer"];
            string guid = (string)pointer["guid"];
            string path = AssetDatabase.GUIDToAssetPath(guid);
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            Require(prefab, "Original task prefab is absent: " + row.Name);
            Require(Identify(prefab, guid) == (long)pointer["fileID"], "Original task prefab root differs: " + path);
            var expected = new HashSet<long>(((JObject)row.Value["hierarchy"]["objects"]).Properties().Select(value => (long)value.Value));
            var actual = new HashSet<long>();
            foreach (var transform in prefab.GetComponentsInChildren<Transform>(true))
            {
                Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(transform.gameObject) == 0,
                    "Original task script is missing: " + path + "/" + transform.name);
                actual.Add(Identify(transform.gameObject, guid));
                foreach (var component in transform.GetComponents<Component>())
                {
                    Require(component, "Original task component is absent: " + path);
                    actual.Add(Identify(component, guid));
                }
            }
            Require(actual.SetEquals(expected), "Original task prefab object identities differ: " + path);
            Require(prefab.GetComponentsInChildren<MonoBehaviour>(true).Length
                == (int)row.Value["hierarchy"]["class_counts"]["MonoBehaviour"],
                "Original task prefab script count differs: " + path);
            objectCount += actual.Count;
            prefabCount++;
        }
        return (prefabCount, objectCount);
    }

    static long Identify(Object value, string expectedGuid)
    {
        Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(value, out string guid, out long fileId)
            && guid == expectedGuid, "Original native task object has a different asset identity: " + value.name);
        return fileId;
    }

    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
