using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

public static class CurrentAppearanceConfigValidation
{
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        try
        {
            var input = JObject.Parse(File.ReadAllText(Path.Combine(work, "appearance-config-input.json")));
            string digest;
            using (var hash = SHA256.Create()) digest = BitConverter.ToString(hash.ComputeHash(File.ReadAllBytes(Path.Combine(work, "appearance-config-plan.json")))).Replace("-", "").ToLowerInvariant();
            Require(digest == (string)input["plan_sha256"], "The staged plan changed.");
            var fields = (JObject)input["fields"];
            int assets = 0, carriers = 0, passes = 0;
            foreach (var row in input["targets"])
            {
                string resource = (string)row["resource"];
                if ((bool)row["json"])
                {
                    var text = Resources.Load<TextAsset>(resource);
                    Require(text && JToken.DeepEquals(JObject.Parse(text.text), fields), "The complete current raw JSON carrier did not import: " + resource);
                    carriers++;
                    continue;
                }
                for (int pass = 0; pass < 2; pass++)
                {
                    var config = Resources.Load<AppearanceConfig>(resource);
                    Require(config && config.name == (string)fields["m_Name"], "The actual appearance ScriptableObject did not import: " + resource);
                    var serialized = new SerializedObject(config);
                    foreach (var field in fields.Properties().Where(p => !p.Name.StartsWith("m_", StringComparison.Ordinal)))
                        Compare(serialized.FindProperty(field.Name), field.Value, field.Name);
                    foreach (var entry in fields["mAppearancePresets"])
                    {
                        string id = (string)entry["mId"];
                        var preset = config.GetAppearancePreset(id);
                        Require(preset != null && preset.Id == id, "The original preset lookup lost a current entry: " + id);
                    }
                    Require(config.GetAppearancePreset("__zjcs_absent_preset__") == null, "The original missing-preset branch changed.");
                    foreach (var entry in fields["mAppearanceSkeletonPaths"])
                        Require(config.GetSkeletonPath((string)entry["SkeletonName"]) == (string)entry["Path"], "The original skeleton path lookup differs.");
                    Require(config.AppearanceToHash.Count == fields["mAppearanceHashConfigs"].Count(), "The current complete appearance hash table was lost.");
                    foreach (var entry in fields["mPlayerSkinTypes"])
                        Require(config.GetPlayerSkinType((SkinType)(int)entry["mSkinType"]) != null, "The original player skin lookup differs.");
                    foreach (var entry in fields["mAppendSkinConfigs"])
                        Require(config.GetAppendSkins((AppendSkinType)(int)entry["mAppendSkinType"]).SequenceEqual(entry["mAppendSkins"].Values<string>()), "The original append-skin lookup differs.");
                    foreach (var entry in fields["mPartConfigs"])
                    {
                        var part = config.GetPartConfig((SkinType)(int)entry["SkinType"]);
                        Require(part != null && part.AnimConfigList.Count == entry["AnimConfigList"].Count(), "The original part lookup differs.");
                        foreach (var animation in entry["AnimConfigList"])
                            Require(part.SourceKeyAnimDict[(string)animation["SourceAnim"]].TargetAnim == (string)animation["TargetAnim"], "The original part animation dictionary differs.");
                    }
                    passes++;
                    string assetPath = AssetDatabase.GetAssetPath(config);
                    Resources.UnloadAsset(config);
                    AssetDatabase.ImportAsset(assetPath, ImportAssetOptions.ForceUpdate);
                }
                assets++;
            }
            Require(assets > 0 && carriers > 0 && passes == assets * 2, "The changed schema coverage is incomplete.");
            File.WriteAllText(Path.Combine(work, "appearance-config-result.json"), new JObject {
                ["completed"] = true, ["plan_sha256"] = digest, ["typed_assets"] = assets, ["raw_carriers"] = carriers,
                ["cold_import_passes"] = passes, ["complete_serialized_field_comparison"] = true,
                ["original_public_lookups"] = true, ["presets"] = fields["mAppearancePresets"].Count()
            }.ToString());
            Debug.Log("CURRENT_APPEARANCE_CONFIG_PASS: changed serialized fields, complete current values and original public lookups survived import/reimport.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }

    private static void Compare(SerializedProperty property, JToken expected, string path)
    {
        Require(property != null, "Current serialized field is absent: " + path);
        if (expected is JArray array)
        {
            Require(property.isArray && property.arraySize == array.Count, "Current array length differs: " + path);
            for (int i = 0; i < array.Count; i++) Compare(property.GetArrayElementAtIndex(i), array[i], path + "/" + i);
        }
        else if (expected is JObject obj)
            foreach (var field in obj.Properties()) Compare(property.FindPropertyRelative(field.Name), field.Value, path + "/" + field.Name);
        else
        {
            bool equal;
            switch (property.propertyType)
            {
                case SerializedPropertyType.Boolean: equal = property.boolValue == (expected.Type == JTokenType.Boolean ? (bool)expected : (long)expected != 0); break;
                case SerializedPropertyType.Integer: equal = property.longValue == (long)expected; break;
                case SerializedPropertyType.Enum: equal = property.intValue == (int)expected; break;
                case SerializedPropertyType.Float: equal = BitConverter.GetBytes(property.floatValue).SequenceEqual(BitConverter.GetBytes((float)(double)expected)); break;
                case SerializedPropertyType.String: equal = property.stringValue == (string)expected; break;
                default: throw new InvalidDataException("Review unsupported current serialized field: " + path + " " + property.propertyType);
            }
            Require(equal, "The complete current serialized value differs: " + path);
        }
    }

    private static void Require(bool value, string message)
    { if (!value) throw new InvalidDataException(message); }
}
