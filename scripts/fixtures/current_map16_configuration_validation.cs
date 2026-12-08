using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Presentation.World;

public static class CurrentMap16ConfigurationValidation
{
    const string Key = "Zjcs.CurrentMap16Configuration";
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Actual map16 configuration validation").AddComponent<CurrentMap16ConfigurationRunner>();
        };
    }
    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        EditorApplication.isPlaying = true;
    }
    internal static void Finish(string error, int fields)
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        File.WriteAllText(Path.Combine(work, "map16-configuration-result.json"),
            JsonUtility.ToJson(new Result { passed = error == null, error = error, addedTemplateFields = fields }, true));
        SessionState.SetBool(Key, false);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
    [Serializable] sealed class Result { public bool passed; public string error; public int addedTemplateFields; }
}

public sealed class CurrentMap16ConfigurationRunner : MonoBehaviour
{
    [Serializable] sealed class Fixture { public FileRecord[] files; public string definition, sourceManifest, templates; public int entityCount; }
    [Serializable] sealed class FileRecord { public string path, sha256; }
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    static string Hash(byte[] raw)
    {
        using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(raw)).Replace("-", "").ToLowerInvariant();
    }
    void Start()
    {
        int fields = 0;
        try { fields = Check(); CurrentMap16ConfigurationValidation.Finish(null, fields); }
        catch (Exception error) { Debug.LogException(error); CurrentMap16ConfigurationValidation.Finish(error.ToString(), fields); }
    }
    int Check()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var fixture = JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work, "map16-configuration-fixture.json")));
        foreach (var file in fixture.files)
        {
            var text = AssetDatabase.LoadAssetAtPath<TextAsset>(file.path);
            Require(text && Hash(text.bytes) == file.sha256, "Unity import changed source text: " + file.path);
            Require(JToken.Parse(text.text) != null, "Imported JSON must deserialize: " + file.path);
        }
        var definition = AssetDatabase.LoadAssetAtPath<TextAsset>(fixture.definition);
        var source = AssetDatabase.LoadAssetAtPath<TextAsset>(fixture.sourceManifest);
        var entry = new OfficialWorldMapAssetCatalog.Entry { ClassId = 16, DefinitionJson = definition, SourceManifestJson = source };
        var catalog = ScriptableObject.CreateInstance<OfficialWorldMapAssetCatalog>();
        typeof(OfficialWorldMapAssetCatalog).GetField("entries", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)
            .SetValue(catalog, new[] { entry });
        var loaded = catalog.LoadMap(16);
        Require(loaded.Definition.ClassId == 16 && loaded.Definition.Entities.Length == fixture.entityCount,
            "Production map catalog must load the selected current placements");
        Require(loaded.Definition.Entities.Select(row => row.Id).Distinct().Count() == fixture.entityCount,
            "Production map definitions must retain unique placement identities");
        Require(loaded.Definition.Navigation.Width == 140 && loaded.Definition.Navigation.Height == 120,
            "Current navigation dimensions must remain original");
        var owner = new GameObject("Actual world map provider");
        var provider = owner.AddComponent<OfficialWorldMapAssetProvider>();
        var serialized = new SerializedObject(provider);
        serialized.FindProperty("catalog").objectReferenceValue = catalog;
        serialized.ApplyModifiedPropertiesWithoutUndo();
        Require(provider.Load(16).Definition.SourceManifestSha256 == loaded.Definition.SourceManifestSha256,
            "Both production loading paths must accept the current source identity");
        entry.DefinitionJson = new TextAsset(definition.text + "\n");
        bool rejected = false;
        try { catalog.LoadMap(16); } catch (InvalidOperationException) { rejected = true; }
        Require(rejected, "Production loader must still reject altered definition bytes");
        entry.DefinitionJson = definition;
        var sourceJson = JObject.Parse(source.text);
        foreach (var input in sourceJson["inputs"])
        {
            string name = (string)input["path"];
            byte[] raw = File.ReadAllBytes(Path.Combine(work, "package", name));
            Require(Hash(raw) == (string)input["sha256"], "Current source input identity: " + name);
        }
        var templates = JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>(fixture.templates).text);
        int added = 0;
        foreach (var template in templates.Properties())
        foreach (string component in new[] { "StageBehStageComponent", "StageBehStageCampComponent" })
        {
            var record = template.Value[component];
            if (record == null) continue;
            var list = record["StateMapStageFastForwardTypes"] as JArray;
            Require(list != null && list.Count == 0, "Current added template field must deserialize as the original empty list");
            Require(record["FastForwardType"] != null && record["StageInfoList"] is JArray,
                "Existing fast-forward settings and stage list must remain readable");
            added++;
        }
        Require(added > 0, "The changed template format must actually be exercised");
        Debug.Log("Current map16 imports, production loaders, source hashes and template fields passed: " + added);
        return added;
    }
}
