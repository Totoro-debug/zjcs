using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using MessagePack.Formatters;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.SharedSerialization;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Editor.CurrentSharedMap
{
    public static class CurrentSharedMapFormatValidation
    {
        public static void Run()
        {
            try
            {
                string work = Environment.GetEnvironmentVariable("ZJCS_SHARED_RESOURCE_WORK");
                string output = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
                var input = JObject.Parse(File.ReadAllText(Path.Combine(work, "changed-format-samples.json")));
                Require(!string.IsNullOrEmpty((string)input["manifest"]), "Current source identity differs.");
                Require(Sha(File.ReadAllBytes(Path.Combine(work, "complete-shared-resource-plan.json"))) == (string)input["plan_sha256"], "Staged plan changed.");
                var catalog = Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog");
                using (var shared = new NativeMap14SharedAssemblies(catalog))
                {
                    var lookup = Resources.Load<TextAsset>("Map14/SharedSerialization/formatter-map");
                    var resolver = new NativeSharedFormatterResolver(shared.Shared, lookup.text);
                    var get = typeof(NativeSharedFormatterResolver).GetMethod("GetFormatter");
                    int count = 0;
                    var types = new System.Collections.Generic.HashSet<string>();
                    foreach (var row in (JArray)input["samples"])
                    {
                        string name = (string)row["type"];
                        var type = shared.CommonType(name.Replace('.', '+'));
                        var formatter = get.MakeGenericMethod(type).Invoke(resolver, null);
                        var contract = typeof(IMessagePackFormatter<>).MakeGenericType(type);
                        byte[] raw = Convert.FromBase64String((string)row["raw"]);
                        object[] args = { raw, 0, resolver, 0 };
                        object value = contract.GetMethod("Deserialize").Invoke(formatter, args);
                        Require((int)args[3] == raw.Length, "Native formatter did not consume the complete sample: " + name);
                        Equal(value, row["expected"], name);
                        object[] write = { null, 0, value, resolver };
                        int length = (int)contract.GetMethod("Serialize").Invoke(formatter, write);
                        object[] reread = { (byte[])write[0], 0, resolver, 0 };
                        object restored = contract.GetMethod("Deserialize").Invoke(formatter, reread);
                        Require((int)reread[3] == length, "Native roundtrip left unconsumed bytes: " + name);
                        Equal(restored, row["expected"], name + ".roundtrip");
                        types.Add(name);
                        count++;
                    }
                    Require(types.Count == 9 && count > 9, "Changed schema sample coverage is incomplete.");
                    File.WriteAllText(Path.Combine(output, "changed-format-result.json"), new JObject {
                        ["completed"] = true, ["manifest"] = input["manifest"], ["plan_sha256"] = input["plan_sha256"],
                        ["samples"] = count, ["types"] = new JArray(types.OrderBy(t => t)),
                        ["native_read_and_roundtrip"] = true, ["source_field_comparison"] = true,
                        ["engine"] = Application.unityVersion }.ToString());
                    Debug.Log("CURRENT_SHARED_MAP_FORMAT_PASS: native field and roundtrip samples=" + count + ", types=" + types.Count);
                }
                EditorApplication.Exit(0);
            }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static void Equal(object actual, JToken expected, string path)
        {
            if (expected.Type == JTokenType.Null) { Require(actual == null, "Expected null: " + path); return; }
            Require(actual != null, "Unexpected null: " + path);
            if (expected is JObject obj)
            {
                foreach (var field in obj.Properties())
                {
                    if (field.Name.StartsWith("_unused_", StringComparison.Ordinal)) continue;
                    if (field.Name == "_type")
                    {
                        Require(actual.GetType().FullName == (string)field.Value, "Polymorphic type differs: " + path);
                        continue;
                    }
                    if (actual is IDictionary dictionary)
                    {
                        var keys = dictionary.Keys.Cast<object>().Where(k => Convert.ToString(k, CultureInfo.InvariantCulture) == field.Name).ToArray();
                        Require(keys.Length == 1, "Dictionary key differs: " + path + "." + field.Name);
                        Equal(dictionary[keys[0]], field.Value, path + "." + field.Name);
                        continue;
                    }
                    var member = actual.GetType().GetField(field.Name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                    Require(member != null, "Native field is absent: " + path + "." + field.Name);
                    Equal(member.GetValue(actual), field.Value, path + "." + field.Name);
                }
                if (actual is IDictionary map) Require(map.Count == obj.Count, "Dictionary count differs: " + path);
                return;
            }
            if (expected is JArray array)
            {
                object[] values;
                if (actual is Vector2 v2) values = new object[] { v2.x, v2.y };
                else if (actual is Vector3 v3) values = new object[] { v3.x, v3.y, v3.z };
                else if (actual is Vector4 v4) values = new object[] { v4.x, v4.y, v4.z, v4.w };
                else values = ((IEnumerable)actual).Cast<object>().ToArray();
                Require(values.Length == array.Count, "Array count differs: " + path);
                for (int i = 0; i < values.Length; i++) Equal(values[i], array[i], path + "[" + i + "]");
                return;
            }
            if (expected.Type == JTokenType.Float)
            {
                double value = Convert.ToDouble(actual, CultureInfo.InvariantCulture), target = (double)expected;
                Require(Math.Abs(value - target) <= Math.Max(1e-7, Math.Abs(target) * 1e-7), "Float differs: " + path);
                return;
            }
            if (expected.Type == JTokenType.Integer)
            {
                Require(Convert.ToDecimal(actual, CultureInfo.InvariantCulture) == (decimal)expected, "Integer differs: " + path);
                return;
            }
            Require(JToken.DeepEquals(JToken.FromObject(actual), expected), "Value differs: " + path);
        }

        private static string Sha(byte[] raw)
        { using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(raw)).Replace("-", "").ToLowerInvariant(); }
        private static void Require(bool value, string message)
        { if (!value) throw new InvalidDataException(message); }
    }
}
