using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor.Build;
using UnityEngine;
using Zjcs.Offline.BattleNativePlayables;

namespace Zjcs.Editor
{
    public sealed partial class OfficialBattleWwisePackageBuild
    {
        private static void AddMap10Packages(string root, List<Output> result)
        {
            const string catalogPath = "unity/Assets/Official/World/Map/10/Resources/Map10/Audio/native-sound.json";
            var source = JsonUtility.FromJson<SourceConfiguration>(File.ReadAllText(Path.Combine(root, "official-source.json")));
            var receipt = JsonUtility.FromJson<Receipt>(File.ReadAllText(Path.Combine(root,
                "assets/reference/official-map/map10-native-audio-source-manifest.json")));
            var asset = Resources.Load<TextAsset>("Map10/Audio/native-sound");
            var catalog = asset != null ? JsonUtility.FromJson<Catalog>(asset.text) : null;
            if (source == null || receipt == null || catalog == null || string.IsNullOrEmpty(source.active)
                || receipt.manifest != source.active || catalog.manifest != source.active
                || catalog.sdk_version != "2022.1.18.8567" || catalog.packages == null || catalog.packages.Length == 0
                || receipt.outputs == null)
                throw new BuildFailedException("Original island sound package source is incomplete.");
            var expected = new Dictionary<string, Output>(StringComparer.OrdinalIgnoreCase);
            Output catalogOutput = null;
            foreach (var output in receipt.outputs)
            {
                if (output.path == catalogPath) catalogOutput = output;
                if (output.path.StartsWith(Prefix, StringComparison.Ordinal) && output.path.EndsWith(".pck", StringComparison.Ordinal))
                    expected.Add(output.path.Substring(Prefix.Length), output);
            }
            if (catalogOutput == null || expected.Count != catalog.packages.Length)
                throw new BuildFailedException("Original island sound catalog and source receipt disagree.");
            Verify(Path.Combine(root, catalogPath), catalogOutput);
            var installed = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var output in result) installed.Add(output.path.Substring(Prefix.Length));
            foreach (var entry in catalog.packages)
            {
                string name = entry.file;
                if (string.IsNullOrEmpty(name) || name != Path.GetFileName(name) || name != entry.bank + ".pck"
                    || !expected.TryGetValue(name, out Output output) || !installed.Add(name))
                    throw new BuildFailedException("Unbound or conflicting original island sound package: " + name);
                expected.Remove(name);
                Verify(Path.Combine(OfflineBattleWwisePackages.DirectoryPath, name), output);
                result.Add(output);
            }
            if (expected.Count != 0) throw new BuildFailedException("Original island sound package coverage differs.");
        }
    }
}
