using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.Progression;

public static class CookingInputIdentityValidation
{
    static int checks;
    static void Require(bool value, string message)
    { checks++; if (!value) throw new InvalidOperationException(message); }
    static string Hash(string value)
    { using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(value))).Replace("-", "").ToLowerInvariant(); }
    static void Reject(Action action, string message)
    {
        bool rejected = false;
        try { action(); } catch (InvalidOperationException) { rejected = true; }
        Require(rejected, message);
    }
    public static void Run()
    {
        try {
            var catalog = OfficialCookingCatalog.LoadDefault();
            Require(catalog.Data.manifest == "911_156995" && catalog.Recipes.Count > 0, "Current complete cooking catalog loads.");
            foreach (string manifest in new[] { null, "", "884_156692", "unrecognized" }) {
                catalog.Data.manifest = manifest;
                Require(!OfficialCookingCatalog.IsValid(catalog.Data), "Reject cooking catalog version: " + manifest);
            }
            catalog.Data.manifest = "911_156995";
            Require(OfficialCookingCatalog.IsValid(catalog.Data), "Restore current catalog identity.");
            string effects = Resources.Load<TextAsset>("Cooking/cooking-effects-current").text;
            string numeric = Resources.Load<TextAsset>("Cooking/cooking-skill-properties-current").text;
            string hashes = Resources.Load<TextAsset>("Cooking/cooking-effects-current-hashes").text;
            Require(OfflineCookingEffectCatalog.Load(effects, numeric, hashes) != null, "Current effect and numeric inputs load together.");
            foreach (string manifest in new[] { "", "884_156692", "unrecognized" }) {
                Reject(() => OfflineCookingEffectCatalog.Load(effects, numeric, hashes.Replace("911_156995", manifest)), "Reject receipt version.");
                string changed = effects.Replace("911_156995", manifest);
                string changedHashes = hashes.Replace(Hash(effects), Hash(changed));
                Reject(() => OfflineCookingEffectCatalog.Load(changed, numeric, changedHashes), "Reject effect version even with a matching digest.");
            }
            Reject(() => OfflineCookingEffectCatalog.Load(effects + " ", numeric, hashes), "Reject altered effects.");
            Reject(() => OfflineCookingEffectCatalog.Load(effects, numeric + " ", hashes), "Reject altered numeric input.");
            string otherNumeric = numeric.Replace("911_156995", "884_156692");
            Reject(() => OfflineCookingEffectCatalog.Load(effects, otherNumeric, hashes.Replace(Hash(numeric), Hash(otherNumeric))), "Reject numeric version even with a matching digest.");
            Debug.Log("COOKING_INPUT_IDENTITY_PASSED: " + checks);
            EditorApplication.Exit(0);
        } catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
