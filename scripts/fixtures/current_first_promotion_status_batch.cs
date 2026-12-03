using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Official.EntityViews;

public static class CurrentFirstPromotionStatusBatch
{
    static readonly Action[] Cases = new Action[] { /* CASES */ };
    static readonly List<int> Checked = new List<int>();
    const string Active = "CurrentFirstPromotionStatusBatch.Active";
    const string Index = "CurrentFirstPromotionStatusBatch.Index";
    static int errors;
    static bool finished;
    static string Work => Environment.GetEnvironmentVariable("ZJCS_STATUS_VIEW_VALIDATION_DIR");
    static JObject Input => JObject.Parse(File.ReadAllText(Path.Combine(Work, "input.json")));
    [InitializeOnLoadMethod]
    static void InstallLogListener()
    {
        Application.logMessageReceived += (_, __, type) => {
            if (SessionState.GetBool(Active, false) &&
                (type == LogType.Error || type == LogType.Assert || type == LogType.Exception)) errors++;
        };
    }
    public static void Run()
    {
        string owner = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if (!File.Exists(Path.Combine(owner, ".zjcs-validation.json")) ||
            !Path.GetFullPath(Application.dataPath).StartsWith(owner + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned isolated status validation project required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        SessionState.SetInt(Index, 0);
        Checked.Clear(); errors = 0; finished = false;
        Next();
    }
    public static void CheckPrefab(GameObject prefab, int id)
    {
        var row = Input["cases"].Single(r => (int)r["id"] == id);
        string path = AssetDatabase.GetAssetPath(prefab);
        if (path != (string)row["path"]) throw new InvalidOperationException("Incorrect staged prefab " + id);
        string fullPath = Path.Combine(Path.GetDirectoryName(Application.dataPath), path);
        if (Sha(File.ReadAllBytes(fullPath)) != (string)row["sha256"] ||
            Sha(File.ReadAllBytes(fullPath + ".meta")) != (string)row["meta_sha256"])
            throw new InvalidOperationException("Changed staged prefab or GUID metadata " + id);
        var drivers = prefab.GetComponentsInChildren<ECViewDriver>(true);
        if (drivers.Length != 1 || drivers[0].name != id + "_view")
            throw new InvalidOperationException("Current native driver hierarchy " + id);
        var serialized = new SerializedObject(drivers[0]);
        var iterator = serialized.GetIterator();
        var types = new Dictionary<long, string>();
        while (iterator.Next(true))
        {
            if (iterator.propertyType != SerializedPropertyType.ManagedReference || iterator.managedReferenceId < 0) continue;
            if (iterator.managedReferenceValue == null) throw new InvalidOperationException("Missing managed reference " + id);
            types[iterator.managedReferenceId] = iterator.managedReferenceFullTypename;
        }
        var expected = row["types"].Values<string>().OrderBy(x => x).ToArray();
        if (!types.Values.OrderBy(x => x).SequenceEqual(expected))
            throw new InvalidOperationException("Current managed registry types " + id + ": " + string.Join(",", types.Values));
        Checked.Add(id);
        Debug.Log("CURRENT_FIRST_PROMOTION_STATUS_BEGIN " + id);
    }
    public static void Next()
    {
        if (finished) return;
        int index = SessionState.GetInt(Index, 0);
        if (index < Cases.Length) { SessionState.SetInt(Index, index + 1); Cases[index](); return; }
        try
        {
            if (errors != 0 || !Checked.SequenceEqual(Input["cases"].Select(r => (int)r["id"])))
                throw new InvalidOperationException("Incomplete status coverage or unexpected runtime errors: " + errors);
            foreach (var row in Input["cases"])
            {
                var result = JObject.Parse(File.ReadAllText(Path.Combine(Work, (int)row["id"] + "-result.json")));
                if (!(bool)result["passed"]) throw new InvalidOperationException("Status case did not pass");
            }
            finished = true;
            SessionState.SetBool(Active, false);
            Write(null);
            Debug.Log("CURRENT_FIRST_PROMOTION_STATUS_BATCH_OK");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Fail(error); }
    }
    public static void Fail(Exception error)
    {
        if (finished) return;
        finished = true;
        SessionState.SetBool(Active, false);
        Write(error);
        Debug.LogException(error);
        EditorApplication.Exit(1);
    }
    static void Write(Exception error)
    {
        File.WriteAllText(Path.Combine(Work, "result.json"), new JObject {
            ["completed"] = error == null, ["error"] = error?.ToString(), ["errors"] = errors,
            ["plan_sha256"] = Input["plan_sha256"], ["ids"] = new JArray(Checked)
        }.ToString());
    }
    static string Sha(byte[] raw)
    {
        using (var hash = SHA256.Create())
            return BitConverter.ToString(hash.ComputeHash(raw)).Replace("-", "").ToLowerInvariant();
    }
}
