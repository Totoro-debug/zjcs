using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using Zjcs.Offline.BattleNativePlayables;

namespace Zjcs.Editor
{
    // Copy raw packages after BuildPlayer; do not duplicate them in the source
    // StreamingAssets tree or pass native package bytes through Unity importers.
    public sealed partial class OfficialBattleWwisePackageBuild : IPreprocessBuildWithReport, IPostprocessBuildWithReport
    {
        [Serializable] private sealed class Entry { public string file, bank; }
        [Serializable] private sealed class Catalog { public string manifest, sdk_version, current_packages; public Entry[] packages; }
        [Serializable] private sealed class Output { public string path, sha256; public long bytes; }
        [Serializable] private sealed class Receipt { public string manifest; public Output[] outputs; }
        [Serializable] private sealed class RoutingOverride
        { public Output previous_output, output; public string source_package; }
        [Serializable] private sealed class RoutingReceipt
        { public string manifest; public Output base_source; public RoutingOverride[] overrides; }
        [Serializable] private sealed class CurrentPackages
        { public string manifest; public bool complete; public Output base_source; public Output[] outputs; }
        [Serializable] private sealed class SourceConfiguration { public string active; }
        private const string Prefix = "unity/" + OfflineBattleWwisePackages.AssetDirectory + "/";
        public int callbackOrder => 10000;

        public void OnPreprocessBuild(BuildReport report)
        {
            if (report.summary.platform == BuildTarget.StandaloneWindows64) ValidatePackages();
        }

        public void OnPostprocessBuild(BuildReport report)
        {
            if (report.summary.platform != BuildTarget.StandaloneWindows64) return;
            Deliver(report.summary.outputPath);
        }

        public static void Validate() => ValidatePackages();

        public static void DeliverConfiguredPlayer()
        {
            string executable = Environment.GetEnvironmentVariable("ZJCS_WINDOWS_RELEASE_EXE");
            if (string.IsNullOrWhiteSpace(executable) || !File.Exists(executable))
                throw new BuildFailedException("Configure an existing Windows player before delivering sound packages.");
            Deliver(executable);
        }

        public static void Deliver(string executable)
        {
            string player = Path.GetFullPath(executable);
            string destination = Path.Combine(Path.GetDirectoryName(player),
                Path.GetFileNameWithoutExtension(player) + "_Data", "StreamingAssets",
                OfflineBattleWwisePackages.StreamingDirectory);
            Directory.CreateDirectory(destination);
            var packages = ValidatePackages();
            foreach (Output output in packages)
            {
                string name = output.path.Substring(Prefix.Length);
                string target = Path.Combine(destination, name);
                if (File.Exists(target))
                {
                    try { Verify(target, output); continue; }
                    catch (BuildFailedException) { /* Replace only a changed or truncated package. */ }
                }
                string temporary = target + "." + Guid.NewGuid().ToString("N") + ".tmp";
                try
                {
                    File.Copy(Path.Combine(OfflineBattleWwisePackages.DirectoryPath, name), temporary);
                    Verify(temporary, output);
                    if (File.Exists(target)) File.Replace(temporary, target, null);
                    else File.Move(temporary, target);
                }
                finally { if (File.Exists(temporary)) File.Delete(temporary); }
            }
            Debug.Log("[Battle] Bound all " + packages.Count + " original Windows Wwise packages to " + destination);
        }

        private static List<Output> ValidatePackages()
        {
            string root = Path.GetFullPath(Path.Combine(Application.dataPath, "..", ".."));
            string receiptPath = Path.Combine(root,
                "assets/reference/battle-animation/windows-sound-runtime-source-manifest.json");
            var receipt = JsonUtility.FromJson<Receipt>(File.ReadAllText(receiptPath));
            var asset = Resources.Load<TextAsset>("Combat/Wwise/catalog");
            if (asset == null) throw new BuildFailedException("Original sound package catalog is missing.");
            var catalog = JsonUtility.FromJson<Catalog>(asset.text);
            if (string.IsNullOrWhiteSpace(receipt.manifest) || receipt.outputs == null
                || string.IsNullOrWhiteSpace(catalog.manifest) || catalog.sdk_version != "2022.1.18.8567"
                || catalog.packages == null || catalog.packages.Length == 0)
                throw new BuildFailedException("Inspect changed original sound package source/version.");
            var expected = new Dictionary<string, Output>(StringComparer.OrdinalIgnoreCase);
            foreach (Output output in receipt.outputs)
                if (output.path.StartsWith(Prefix, StringComparison.Ordinal) && output.path.EndsWith(".pck", StringComparison.Ordinal))
                    expected.Add(output.path.Substring(Prefix.Length), output);
            ApplyRoutingOverrides(root, receiptPath, expected);
            bool currentComplete = ApplyCurrentPackages(root, receiptPath, catalog.current_packages, catalog.manifest, expected);
            if (!currentComplete && catalog.manifest != receipt.manifest)
                throw new BuildFailedException("Partial sound package updates require their original base manifest.");
            if (expected.Count != catalog.packages.Length)
                throw new BuildFailedException("Original sound package catalog and source receipt disagree.");
            var result = new List<Output>();
            bool minimum = false;
            foreach (Entry entry in catalog.packages)
            {
                string name = entry.file;
                if (string.IsNullOrEmpty(name) || name != Path.GetFileName(name)
                    || name != entry.bank + ".pck" || !expected.TryGetValue(name, out Output output))
                    throw new BuildFailedException("Unbound original sound package: " + name);
                expected.Remove(name);
                minimum |= entry.bank == "Minimum";
                Verify(Path.Combine(OfflineBattleWwisePackages.DirectoryPath, name), output);
                result.Add(output);
            }
            if (!minimum || expected.Count != 0)
                throw new BuildFailedException("The original Minimum/Init package chain is incomplete.");
            AddMap10Packages(root, result);
            return result;
        }

        private static bool ApplyCurrentPackages(string root, string receiptPath, string configured, string catalogManifest,
            Dictionary<string, Output> expected)
        {
            if (string.IsNullOrEmpty(configured)) return false;
            const string sourcePath = "assets/reference/battle-animation/current-sound-packages-source-manifest.json";
            if (configured != sourcePath)
                throw new BuildFailedException("Current sound package registry is unbound.");
            var current = JsonUtility.FromJson<CurrentPackages>(File.ReadAllText(Path.Combine(root, sourcePath)));
            var source = JsonUtility.FromJson<SourceConfiguration>(File.ReadAllText(Path.Combine(root, "official-source.json")));
            if (current == null || source == null || string.IsNullOrWhiteSpace(source.active)
                || current.manifest != source.active || current.outputs == null || current.outputs.Length == 0
                || current.base_source == null
                || current.base_source.path != "assets/reference/battle-animation/windows-sound-runtime-source-manifest.json")
                throw new BuildFailedException("Current sound package registry source differs.");
            Verify(receiptPath, current.base_source);
            var added = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (Output output in current.outputs)
            {
                if (output == null || string.IsNullOrEmpty(output.path))
                    throw new BuildFailedException("Current sound package registry contains an empty output.");
                if (!output.path.EndsWith(".pck", StringComparison.Ordinal)) continue;
                string name = output.path.StartsWith(Prefix, StringComparison.Ordinal)
                    ? output.path.Substring(Prefix.Length) : null;
                if (string.IsNullOrEmpty(name) || name != Path.GetFileName(name) || !added.Add(name))
                    throw new BuildFailedException("Current sound package registry contains an invalid or duplicated package.");
                expected[name] = output;
            }
            if (added.Count == 0) throw new BuildFailedException("Current sound package registry contains no packages.");
            if (current.complete)
            {
                if (catalogManifest != current.manifest || added.Count != expected.Count)
                    throw new BuildFailedException("Complete current sound package coverage differs from its catalog.");
                foreach (string name in expected.Keys)
                    if (!added.Contains(name))
                        throw new BuildFailedException("Complete current sound package registry omits " + name);
            }
            return current.complete;
        }

        private static void ApplyRoutingOverrides(string root, string receiptPath,
            Dictionary<string, Output> expected)
        {
            string routingPath = Path.Combine(root,
                "assets/reference/battle-animation/windows-sound-routing-source-manifest.json");
            if (!File.Exists(routingPath)) return;
            var routing = JsonUtility.FromJson<RoutingReceipt>(File.ReadAllText(routingPath));
            if (routing == null || string.IsNullOrWhiteSpace(routing.manifest)
                || routing.base_source == null || routing.overrides == null
                || routing.base_source.path != "assets/reference/battle-animation/windows-sound-runtime-source-manifest.json")
                throw new BuildFailedException("Current sound routing source is incomplete.");
            Verify(receiptPath, routing.base_source);
            var replaced = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (RoutingOverride replacement in routing.overrides)
            {
                Output output = replacement?.output, previous = replacement?.previous_output;
                if (output == null || previous == null || output.path != previous.path
                    || string.IsNullOrWhiteSpace(replacement.source_package)
                    || !output.path.StartsWith(Prefix, StringComparison.Ordinal))
                    throw new BuildFailedException("Current sound routing package is unbound.");
                string name = output.path.Substring(Prefix.Length);
                if (!replaced.Add(name) || !expected.TryGetValue(name, out Output original)
                    || original.path != previous.path || original.bytes != previous.bytes
                    || original.sha256 != previous.sha256)
                    throw new BuildFailedException("Current sound routing does not match its original package.");
                expected[name] = output;
            }
        }

        private static void Verify(string file, Output expected)
        {
            if (!File.Exists(file) || new FileInfo(file).Length != expected.bytes)
                throw new BuildFailedException("Missing or truncated original sound package: " + file);
            using (var stream = File.OpenRead(file))
            using (var algorithm = SHA256.Create())
            {
                string hash = BitConverter.ToString(algorithm.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                if (hash != expected.sha256)
                    throw new BuildFailedException("Changed original sound package: " + file);
            }
        }
    }
}
