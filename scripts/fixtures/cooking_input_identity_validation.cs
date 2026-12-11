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
    [Serializable] sealed class Identity { public string manifest; public string Manifest; }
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
            string catalogManifest = catalog.Data.manifest;
            Require(!string.IsNullOrWhiteSpace(catalogManifest) && catalog.Recipes.Count > 0, "Complete cooking catalog loads.");
            foreach (string manifest in new[] { null, "" }) {
                catalog.Data.manifest = manifest;
                Require(!OfficialCookingCatalog.IsValid(catalog.Data), "Reject missing cooking catalog identity: " + manifest);
            }
            catalog.Data.manifest = "unrecognized";
            Require(OfficialCookingCatalog.IsValid(catalog.Data), "Accept structurally valid cooking catalog identity.");
            catalog.Data.manifest = catalogManifest;
            Require(OfficialCookingCatalog.IsValid(catalog.Data), "Restore cooking catalog identity.");
            string effects = Resources.Load<TextAsset>("Cooking/cooking-effects-current").text;
            string numeric = Resources.Load<TextAsset>("Cooking/cooking-skill-properties-current").text;
            string hashes = Resources.Load<TextAsset>("Cooking/cooking-effects-current-hashes").text;
            string sourceManifest = JsonUtility.FromJson<Identity>(effects).Manifest;
            Require(OfflineCookingEffectCatalog.Load(effects, numeric, hashes) != null, "Current effect and numeric inputs load together.");
            foreach (string manifest in new[] { "", "unrecognized" }) {
                Reject(() => OfflineCookingEffectCatalog.Load(effects, numeric, hashes.Replace(sourceManifest, manifest)), "Reject mismatched effect identity.");
                string changed = effects.Replace(sourceManifest, manifest);
                string changedHashes = hashes.Replace(Hash(effects), Hash(changed));
                Reject(() => OfflineCookingEffectCatalog.Load(changed, numeric, changedHashes), "Reject mismatched numeric identity.");
                string changedNumeric = numeric.Replace(sourceManifest, manifest);
                string alignedHashes = changedHashes.Replace(sourceManifest, manifest)
                    .Replace(Hash(numeric), Hash(changedNumeric));
                if (string.IsNullOrEmpty(manifest))
                    Reject(() => OfflineCookingEffectCatalog.Load(changed, changedNumeric, alignedHashes), "Reject missing aligned identity.");
                else
                    Require(OfflineCookingEffectCatalog.Load(changed, changedNumeric, alignedHashes) != null, "Accept aligned non-version identity.");
            }
            Reject(() => OfflineCookingEffectCatalog.Load(effects + " ", numeric, hashes), "Reject altered effects.");
            Reject(() => OfflineCookingEffectCatalog.Load(effects, numeric + " ", hashes), "Reject altered numeric input.");
            string otherNumeric = numeric.Replace(sourceManifest, "other");
            Reject(() => OfflineCookingEffectCatalog.Load(effects, otherNumeric, hashes.Replace(Hash(numeric), Hash(otherNumeric))), "Reject mismatched numeric identity.");
            Debug.Log("COOKING_INPUT_IDENTITY_PASSED: " + checks);
            EditorApplication.Exit(0);
        } catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
