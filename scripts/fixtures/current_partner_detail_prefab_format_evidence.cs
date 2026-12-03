using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;

public static class CurrentPartnerDetailPrefabFormatEvidence
{
    static readonly HashSet<string> Seen = new HashSet<string>();
    static readonly List<string> Cases = new List<string>();
    static string DirectoryPath => Environment.GetEnvironmentVariable("ZJCS_PREFAB_VALIDATION_DIR");
    static JObject Input => JObject.Parse(File.ReadAllText(Path.Combine(DirectoryPath, "input.json")));
    public static void Check(GameObject instance, GameObject prefab, string mode, int id)
    {
        string path = AssetDatabase.GetAssetPath(prefab);
        var row = Input["prefabs"].Single(r => (string)r["path"] == path);
        using (var hash = SHA256.Create())
        {
            string fullPath = Path.Combine(Path.GetDirectoryName(Application.dataPath), path);
            string digest = BitConverter.ToString(hash.ComputeHash(File.ReadAllBytes(fullPath))).Replace("-", "").ToLowerInvariant();
            if (digest != (string)row["sha256"]) throw new InvalidOperationException("Staged prefab hash: " + path);
        }
        foreach (var root in new[] { prefab, instance })
            foreach (var component in root.GetComponentsInChildren<Component>(true))
                if (!component || component.GetType().Name == (string)row["removed_type"])
                    throw new InvalidOperationException("Missing script or obsolete Bloom component: " + path);
        if (!Seen.Add(path)) throw new InvalidOperationException("Repeated prefab coverage: " + path);
        Cases.Add(mode + ":" + id);
    }
    public static Exception Finish(Exception error)
    {
        var input = Input;
        try
        {
            if (error == null)
            {
                if (!Seen.SetEquals(input["prefabs"].Select(r => (string)r["path"])))
                    throw new InvalidOperationException("Incomplete staged prefab coverage");
                if (!new HashSet<string>(Cases).SetEquals(input["selection"].Values<string>()) || Cases.Count != Seen.Count)
                    throw new InvalidOperationException("Incomplete actor case coverage");
                foreach (string item in Cases)
                {
                    var pair = item.Split(':');
                    string filename = "partner-all-" + pair[0] + "-" + pair[1] + ".png";
                    if (!File.Exists(Path.Combine(DirectoryPath, filename))) throw new FileNotFoundException(filename);
                    if (pair[0] == "live" && !File.Exists(Path.Combine(DirectoryPath, "partner-all-live-click-" + pair[1] + ".png")))
                        throw new InvalidOperationException("Missing live click capture");
                }
            }
        }
        catch (Exception failure) { error = failure; }
        File.WriteAllText(Path.Combine(DirectoryPath, "result.json"), new JObject {
            ["completed"] = error == null, ["error"] = error?.ToString(),
            ["plan_sha256"] = input["plan_sha256"], ["prefabs"] = new JArray(Seen.OrderBy(x => x)),
            ["cases"] = new JArray(Cases)
        }.ToString());
        return error;
    }
}
