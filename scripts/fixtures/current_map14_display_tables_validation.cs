using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14DisplayData;

public static class CurrentDisplayTablesValidation
{
    const string Key = "CurrentDisplayTablesValidation";
    public static void Run()
    {
        SessionState.SetBool(Key, true);
        Hook();
        EditorApplication.isPlaying = true;
    }
    [InitializeOnLoadMethod] static void Hook()
    {
        if (!SessionState.GetBool(Key, false)) return;
        EditorApplication.update -= Tick;
        EditorApplication.update += Tick;
    }
    static void Tick()
    {
        if (!EditorApplication.isPlaying || EditorApplication.isCompiling) return;
        SessionState.SetBool(Key, false);
        EditorApplication.update -= Tick;
        Validate();
    }
    static void Validate()
    {
        try
        {
            string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            var expected = JObject.Parse(File.ReadAllText(Path.Combine(work, "display-tables-expected.json")));
            var catalog = Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog");
            using (var shared = new NativeMap14SharedAssemblies(catalog))
            {
                typeof(NativeMap14SharedAssemblies).GetMethod("Load", BindingFlags.NonPublic | BindingFlags.Instance).Invoke(shared, new object[] { "Luban" });
                foreach (var table in expected.Properties())
                {
                    string address = table.Name == "MapInfo" ? "map" : "map_area";
                    byte[] raw = Resources.Load<TextAsset>("Map14/DisplayData/" + address + ".g").bytes;
                    var bufferType = AppDomain.CurrentDomain.GetAssemblies().Single(a => a.GetName().Name == "Luban").GetType("Luban.ByteBuf", true);
                    object buffer = Activator.CreateInstance(bufferType, new object[] { raw });
                    object parsed = Activator.CreateInstance(shared.CommonType("Tb" + table.Name), buffer);
                    int consumed = (int)bufferType.GetProperty("ReaderIndex").GetValue(buffer);
                    if (consumed != raw.Length) throw new InvalidDataException("Incomplete native table read: " + table.Name);
                    object rows = parsed.GetType().GetProperty("DataList").GetValue(parsed);
                    Equal(rows, table.Value, table.Name);
                }
                var previous = GConfig.FileLoader.sFileLoader;
                for (int attempt = 0; attempt < 2; attempt++)
                {
                    using (var data = new NativeMap14DisplayData(shared))
                    {
                        Equal(data.GetMapInfo(14), expected["MapInfo"].Single(r => (int)r["ClassId"] == 14), "map-query");
                        Equal(data.GetAreaInfo(14, 1), expected["MapAreaInfo"].Single(r => (int)r["ClassId"] == 14 && (int)r["Area"] == 1), "area-query");
                        if (data.GetMapInfo(-1) != null || data.GetAreaInfo(14, -1) != null) throw new InvalidDataException("Missing-row query differs.");
                    }
                    if (!ReferenceEquals(previous, GConfig.FileLoader.sFileLoader)) throw new InvalidDataException("Global loader was changed.");
                }
            }
            File.WriteAllText(Path.Combine(work, "display-tables-passed.json"), new JObject { ["completed"] = true,
                ["all_native_rows"] = true, ["query_scope_reopen"] = true, ["engine"] = Application.unityVersion,
                ["plan_sha256"] = Sha(File.ReadAllBytes(Path.Combine(work, "display-tables-plan.json"))),
                ["expected_sha256"] = Sha(File.ReadAllBytes(Path.Combine(work, "display-tables-expected.json"))) }.ToString());
            Debug.Log("CURRENT_DISPLAY_TABLES_PASS");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }

    static void Equal(object actual, JToken expected, string path)
    {
        if (expected.Type == JTokenType.Null) { if (actual != null) throw new InvalidDataException(path); return; }
        if (actual == null) throw new InvalidDataException("Missing " + path);
        if (expected is JObject fields)
        {
            foreach (var field in fields.Properties())
            {
                if (actual is IDictionary dictionary)
                {
                    var keys = dictionary.Keys.Cast<object>().Where(k => Convert.ToInt32(k, CultureInfo.InvariantCulture).ToString(CultureInfo.InvariantCulture) == field.Name).ToArray();
                    if (keys.Length != 1) throw new InvalidDataException("Dictionary key " + path);
                    Equal(dictionary[keys[0]], field.Value, path + "." + field.Name);
                    continue;
                }
                var member = actual.GetType().GetField(field.Name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                if (member == null) throw new InvalidDataException("Missing native field " + path + "." + field.Name);
                Equal(member.GetValue(actual), field.Value, path + "." + field.Name);
            }
        }
        else if (expected is JArray array)
        {
            var values = ((IEnumerable)actual).Cast<object>().ToArray();
            if (values.Length != array.Count) throw new InvalidDataException("Array length " + path);
            for (int i = 0; i < values.Length; i++) Equal(values[i], array[i], path + "[" + i + "]");
        }
        else if (expected.Type == JTokenType.Integer || expected.Type == JTokenType.Float)
        {
            if (Math.Abs(Convert.ToDouble(actual, CultureInfo.InvariantCulture) - (double)expected) > 0.000001)
                throw new InvalidDataException("Numeric field " + path);
        }
        else if (!JToken.DeepEquals(JToken.FromObject(actual), expected)) throw new InvalidDataException("Field " + path);
    }

    static string Sha(byte[] raw)
    { using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(raw)).Replace("-", "").ToLowerInvariant(); }
}
