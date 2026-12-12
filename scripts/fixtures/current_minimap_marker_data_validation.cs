#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.World.MainlineMiniMap;
using Zjcs.Offline.World.NativeMap13;

public static class CurrentMinimapMarkerDataValidation
{
    static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }

    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        Require(Path.GetFullPath(Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar,
            StringComparison.OrdinalIgnoreCase), "Use the owned isolated project.");
        try
        {
            var resource = Resources.Load<TextAsset>("MainlineMiniMap/current-marker-data");
            Require(resource, "Load the staged current marker resource.");
            var source = JObject.Parse(resource.text);
            Require(!string.IsNullOrEmpty((string)source["Manifest"]), "Current source identity.");
            var assets = ScriptableObject.CreateInstance<NativeMap13AssetCatalog>();
            var current = new MainlineMiniMapMarkerCatalog(resource, assets);
            var old = JObject.Parse(File.ReadAllText(Path.Combine(work, "marker-before.json")));
            old["Manifest"] = source["Manifest"];
            var baseline = new MainlineMiniMapMarkerCatalog(new TextAsset(old.ToString()), assets);
            int queries = 0, observedNulls = 0;
            foreach (JObject map in source["Maps"])
            foreach (int entity in map["EntityClasses"].Values<int>())
            {
                var contexts = source["Displays"].OfType<JObject>().Where(row => (int)row["EntityClassId"] == entity)
                    .Select(row => new { Area = (string)row["AreaTag"], Tag = (string)row["Tag"] })
                    .Concat(new[] { new { Area = (string)null, Tag = (string)null },
                        new { Area = "absent-area", Tag = "absent-tag" } }).Distinct();
                foreach (var context in contexts)
                {
                    int id = (int)map["MapClassId"];
                    var selected = current.GetDisplay(entity, id, context.Area, context.Tag);
                    var previous = baseline.GetDisplay(entity, id, context.Area, context.Tag);
                    Require((selected == null) == (previous == null), "Preserve native selector presence.");
                    if (selected != null)
                    {
                        var actual = JObject.FromObject(selected);
                        var expected = JObject.FromObject(previous);
                        foreach (var field in new[] { "DialogIconPrefab", "IconHeadPrefab" })
                        {
                            if (actual[field].Type == JTokenType.Null)
                            {
                                Require((string)expected[field] == "", "Only the native empty icon field becomes null.");
                                observedNulls++;
                                actual[field] = "";
                            }
                        }
                        Require(JToken.DeepEquals(actual, expected), "Retain complete selected display fields and nonempty references.");
                    }
                    Require(current.GetMarker(entity, id, context.Area, context.Tag)
                        == baseline.GetMarker(entity, id, context.Area, context.Tag), "Retain native display override and extension fallback.");
                    queries++;
                }
            }
            int nativeNulls = source["Displays"].OfType<JObject>().Sum(row => new[] { "DialogIconPrefab", "IconHeadPrefab" }
                .Count(field => row[field].Type == JTokenType.Null));
            Require(nativeNulls == 149 && observedNulls > 0 && queries > 1000, "Exercise all installed map/class queries and preserve current null values.");
            var result = new { passed = true, maps = source["Maps"].Count(), queries, nativeNulls, observedNulls };
            File.WriteAllText(Path.Combine(work, "current-marker-data-result.json"), JsonConvert.SerializeObject(result, Formatting.Indented));
            Debug.Log("CURRENT_MINIMAP_MARKER_DATA_PASSED: " + queries + " actual original selector queries.");
            EditorApplication.Exit(0);
        }
        catch (Exception error)
        {
            Debug.LogException(error);
            File.WriteAllText(Path.Combine(work, "current-marker-data-result.json"), JsonConvert.SerializeObject(new { passed = false, error = error.ToString() }));
            EditorApplication.Exit(1);
        }
    }
}
#endif
