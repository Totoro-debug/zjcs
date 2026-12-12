using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Presentation.World;

// Runs only in an isolated validation project with the staged template overlay.
public static class CurrentMap15GroupTemplateValidation
{
    private const string Key = "CurrentMap15GroupTemplateValidation";
    private static bool started;
    private static int errors;

    [Serializable] private sealed class TemplateFile { public string manifest; public Template[] templates; }
    [Serializable] private sealed class Template { public int entityClassId; public Component[] components; }
    [Serializable] private sealed class Component { public string name, json; }
    [Serializable] private sealed class Stage { public int FastForwardType; public int[] StateMapStageFastForwardTypes; public StageInfo[] StageInfoList; }
    [Serializable] private sealed class StageInfo { public int StageId; }
    [Serializable] private sealed class ChangeMap { public int MapClassId; }

    public static void Run()
    {
        SessionState.SetBool(Key, true);
        SessionState.SetInt(Key + ".result", 1);
        SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 240);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        Hook();
        EditorApplication.isPlaying = true;
    }

    [InitializeOnLoadMethod] private static void Hook()
    {
        if (!SessionState.GetBool(Key, false)) return;
        started = false;
        errors = 0;
        EditorApplication.update -= Tick;
        EditorApplication.update += Tick;
        EditorApplication.playModeStateChanged -= Mode;
        EditorApplication.playModeStateChanged += Mode;
    }

    private static void Mode(PlayModeStateChange state)
    {
        if (state != PlayModeStateChange.EnteredEditMode || !SessionState.GetBool(Key, false)) return;
        SessionState.SetBool(Key, false);
        EditorApplication.Exit(SessionState.GetInt(Key + ".result", 1));
    }

    private static void Tick()
    {
        if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", 0))
        {
            Debug.LogError("Map15 template validation timed out.");
            EditorApplication.Exit(1);
            return;
        }
        if (started || !EditorApplication.isPlaying || EditorApplication.isCompiling) return;
        started = true;
        Application.logMessageReceived += Observe;
        new GameObject("Map15 template validation").AddComponent<Runner>().StartCoroutine(Verify());
    }

    private static void Observe(string message, string trace, LogType type)
    {
        if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++;
    }

    private static IEnumerator Verify()
    {
        try
        {
            string directory = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            if (string.IsNullOrEmpty(directory)) throw new InvalidDataException("Missing isolated validation directory.");
            TextAsset asset = Resources.Load<TextAsset>("Map15/Group/entity-templates");
            if (asset == null) throw new InvalidDataException("Template resource is missing.");
            string actualHash;
            using (SHA256 sha = SHA256.Create()) actualHash = BitConverter.ToString(sha.ComputeHash(asset.bytes)).Replace("-", "").ToLowerInvariant();
            if (actualHash != File.ReadAllText(Path.Combine(directory, "expected-template-sha256.txt")).Trim())
                throw new InvalidDataException("Unity loaded a different template payload.");
            TemplateFile file = JsonUtility.FromJson<TemplateFile>(asset.text);
            if (file == null || string.IsNullOrEmpty(file.manifest) || file.templates.Length != 82)
                throw new InvalidDataException("Current template file failed to deserialize.");
            int[] stageIds = { 5001, 5003, 5005, 5013, 5014, 6320, 8601 };
            int[][] expectedStages = { new[] { 1014 }, new[] { 1081 }, new[] { 1092 },
                new[] { 20032, 20033 }, new[] { 20034, 20035 }, new[] { 142 }, new[] { 0 } };
            int[] expectedFastForward = { 4, 7, 7, 7, 7, 0, 7 };
            for (int index = 0; index < stageIds.Length; index++)
            {
                int id = stageIds[index];
                Template template = file.templates.Single(t => t.entityClassId == id);
                string name = id == 8601 ? "StageBehStageCampComponent" : "StageBehStageComponent";
                string json = template.components.Single(c => c.name == name).json;
                Stage stage = JsonUtility.FromJson<Stage>(json);
                if (stage == null || stage.StateMapStageFastForwardTypes == null || stage.StateMapStageFastForwardTypes.Length != 0
                    || stage.FastForwardType != expectedFastForward[index] || stage.StageInfoList == null
                    || !stage.StageInfoList.Select(info => info.StageId).SequenceEqual(expectedStages[index]))
                    throw new InvalidDataException("Current stage configuration failed to deserialize: " + id);
            }
            foreach (int id in new[] { 6004, 6005, 6006 })
            {
                string json = file.templates.Single(t => t.entityClassId == id).components.Single(c => c.name == "StageResultChangeMapComponent").json;
                if (json.Contains("UseConfigNextMapClassId") || JsonUtility.FromJson<ChangeMap>(json).MapClassId != -1)
                    throw new InvalidDataException("Current map transition configuration differs: " + id);
            }
            OfficialMap15GroupDataCatalog catalog = OfficialMap15GroupDataCatalog.LoadDefault();
            foreach (int id in new[] { 15 }.Concat(Enumerable.Range(42001, 53)).Concat(Enumerable.Range(42061, 6)))
                if (catalog.LoadMap(id).map.ClassId != id) throw new InvalidDataException("Map closure failed: " + id);
            if (errors != 0) throw new InvalidDataException("Unity reported errors while loading Map15 templates.");
            File.WriteAllText(Path.Combine(directory, "map15-template-passed.txt"), actualHash);
            SessionState.SetInt(Key + ".result", 0);
            Debug.Log("Current Map15 templates: staged bytes, changed fields and all 60 map closures passed in Play Mode.");
        }
        catch (Exception error) { Debug.LogException(error); }
        Application.logMessageReceived -= Observe;
        yield return null;
        EditorApplication.isPlaying = false;
    }

    private sealed class Runner : MonoBehaviour { }
}
