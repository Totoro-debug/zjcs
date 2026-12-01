using System;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeDelegateTaskDetailUI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Offline.HomeTaskUI;

// Imported resources only; actual NPC/profile operations and Player remain required.
public static class HomeDelegateTaskDetailNativeValidation
{
    public static void Import()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_TASK_WINDOW_VALIDATION_ROOT"));
        string project = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_CART_PROJECT"));
        Require(File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            && Path.GetFullPath(Application.dataPath) == Path.Combine(project, "Assets"), "Owned isolated delegate-detail project required.");
        var receipt = JObject.Parse(File.ReadAllText(Path.Combine(work, "import-source-manifest.json")));
        var counts = HomeTaskWindowNativeValidation.VerifyImportedAssets(receipt);
        var catalog = Resources.Load<OfflineHomeTaskWindowAssets>((string)receipt["resource_key"]);
        Require(catalog && catalog.Prefab && catalog.Texts && catalog.Resources, "Shared task-window catalog is incomplete.");
        var dialog = catalog.Prefab.GetComponent<DelegateTaskDetailDialog>();
        Require(dialog, "Original delegate detail controller is absent.");
        foreach (var field in typeof(DelegateTaskDetailDialog).GetFields(BindingFlags.Instance | BindingFlags.NonPublic)
            .Where(field => field.IsDefined(typeof(SerializeField), true) && typeof(UnityEngine.Object).IsAssignableFrom(field.FieldType)))
            Require((UnityEngine.Object)field.GetValue(dialog), "Original delegate detail reference is absent: " + field.Name);
        var goal = catalog.Prefab.GetComponentInChildren<TaskGoal>(true);
        Require(goal && goal.ConditionItems.Count == 1 && goal.ConditionItems[0] is DelegateTaskConditionItem,
            "Original delegate-specific task condition row is unbound.");
        Require(catalog.Prefab.GetComponentInChildren<NpcFriendshipLevelContent>(true), "Original shared friendship content is absent.");
        foreach (var key in receipt["runtime_resources"]["language_keys"].Values<string>())
            Require(catalog.Text(key) != key || key == "{0}" || key == "{0}/{1}", "Original delegate detail language is absent: " + key);
        foreach (var row in ((JObject)receipt["audio"]).Properties())
        {
            var clip = AssetDatabase.LoadAssetAtPath<AudioClip>(AssetDatabase.GUIDToAssetPath((string)row.Value["pointer"]["guid"]));
            Require(clip && clip.samples > 0 && clip.channels > 0, "Original delegate detail audio is unbound.");
        }
        Debug.Log($"HOME_DELEGATE_TASK_DETAIL_NATIVE_IMPORT_PASSED: {counts.prefabCount} original prefabs; {counts.objectCount} original object identities; native detail/condition/friendship references, shared catalog, language and audio verified. Runtime host, NPC/profile operations and Player remain required.");
    }

    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
