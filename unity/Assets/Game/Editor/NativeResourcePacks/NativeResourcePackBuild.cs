using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;
using Zjcs.Offline.NativeResourcePacks;

namespace Zjcs.Editor.NativeResourcePacks
{
    // Keep a large, self-contained resource set in Unity's native Windows format.
    // Only an owned committed-source snapshot may temporarily omit these files.
    public sealed class NativeResourcePackBuild : IDisposable
    {
        private const string Scope = "Assets/Official/Combat/SkillGraphRuntime/Resources/";
        private const string BundleName = "skill-graphs-win64";
        private const string StateName = "native-resource-build-state.json";
        [Serializable] private sealed class Plan { public string fingerprint; public string[] assets, shared; }
        [Serializable] private sealed class State { public string project, staging, marker; public string[] assets; }
        private readonly string workspace, project, output, statePath;
        private string[] assets;
        private State state;
        public string BundleManifestPath => Path.Combine(output, new DirectoryInfo(output).Name + ".manifest");

        private NativeResourcePackBuild(string workspace)
        {
            this.workspace = Path.GetFullPath(workspace ?? throw new ArgumentNullException(nameof(workspace)));
            project = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
            if ((!File.Exists(Path.Combine(this.workspace, ".zjcs-validation.json"))
                    && !File.Exists(Path.Combine(this.workspace, ".zjcs-release.json")))
                || !File.Exists(Path.Combine(this.workspace, "committed-source-snapshot.json"))
                || !project.Equals(Path.Combine(this.workspace, "source", "unity"), StringComparison.OrdinalIgnoreCase))
                throw new BuildFailedException("Native resource packaging requires an owned committed-source snapshot.");
            CheckPath(this.workspace, project);
            output = Path.Combine(this.workspace, NativeResourcePackScope.DirectoryName);
            statePath = Path.Combine(this.workspace, StateName);
            CheckPath(this.workspace, output);
            CheckPath(this.workspace, statePath);
            Directory.CreateDirectory(output);
            if (File.Exists(statePath)) RestoreState(JsonUtility.FromJson<State>(File.ReadAllText(statePath)));
        }

        public static NativeResourcePackBuild Prepare(string workspace)
        {
            var owner = new NativeResourcePackBuild(workspace);
            owner.Build(); return owner;
        }

        public static void RecoverInterruptedBuild()
        {
            string workspace = WorkspaceFromEnvironment();
            if (!string.IsNullOrEmpty(workspace) && File.Exists(Path.Combine(workspace, StateName)))
                using (new NativeResourcePackBuild(workspace)) { }
        }

        public static string WorkspaceFromEnvironment()
        {
            string workspace = Environment.GetEnvironmentVariable("ZJCS_BUILD_WORKSPACE");
            return string.IsNullOrEmpty(workspace) ? Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR") : workspace;
        }

        private void Build()
        {
            var files = AssetDatabase.GetAllAssetPaths().Where(path => (path.StartsWith("Assets/", StringComparison.Ordinal)
                || path.StartsWith("Packages/", StringComparison.Ordinal)) && !AssetDatabase.IsValidFolder(path)).ToArray();
            var candidates = files.Where(path => path.StartsWith(Scope, StringComparison.Ordinal)).OrderBy(path => path, StringComparer.Ordinal).ToArray();
            var roots = files.Where(path => path.Contains("/Resources/") && !path.Contains("/Editor/")
                    && !path.StartsWith(Scope, StringComparison.Ordinal))
                .Concat(AmbiguousResourceRoots(files))
                .Concat(EditorBuildSettings.scenes.Where(scene => scene.enabled).Select(scene => scene.path))
                .Concat((PlayerSettings.GetPreloadedAssets() ?? Array.Empty<UnityEngine.Object>()).Where(asset => asset).Select(AssetDatabase.GetAssetPath))
                .Distinct().OrderBy(path => path, StringComparer.Ordinal).ToArray();
            if (candidates.Length == 0) throw new BuildFailedException("The declared native resource scope is empty.");
            string fingerprint = Fingerprint(candidates.Concat(roots));
            string planPath = Path.Combine(output, "plan.json");
            var plan = File.Exists(planPath) ? JsonUtility.FromJson<Plan>(File.ReadAllText(planPath)) : null;
            var candidateSet = new HashSet<string>(candidates, StringComparer.Ordinal);
            if (plan == null || plan.fingerprint != fingerprint || plan.assets == null || plan.shared == null
                || plan.assets.Intersect(plan.shared).Any() || !candidateSet.SetEquals(plan.assets.Concat(plan.shared))) {
                var retained = new HashSet<string>(roots, StringComparer.Ordinal);
                var pending = roots;
                int depth = 0;
                while (pending.Length > 0) {
                    var next = new List<string>();
                    for (int start = 0; start < pending.Length; start += 1024)
                        foreach (string dependency in AssetDatabase.GetDependencies(pending.Skip(start).Take(1024).ToArray(), false))
                            if (retained.Add(dependency) && (dependency.StartsWith("Assets/", StringComparison.Ordinal)
                                || dependency.StartsWith("Packages/", StringComparison.Ordinal))) next.Add(dependency);
                    Debug.Log("[Native resources] dependency depth=" + depth++ + " visited=" + retained.Count);
                    pending = next.ToArray();
                }
                plan = new Plan { fingerprint = fingerprint,
                    assets = candidates.Where(path => !retained.Contains(path)).ToArray(), shared = candidates.Where(retained.Contains).ToArray() };
                File.WriteAllText(planPath, JsonUtility.ToJson(plan, true), new UTF8Encoding(false));
            }
            assets = plan.assets;
            if (assets.Length == 0) throw new BuildFailedException("The native resource scope has no independent assets.");
            if (assets.Select(ResourceName).Distinct(StringComparer.OrdinalIgnoreCase).Count() != assets.Length)
                throw new BuildFailedException("Keep ambiguous resource names and their dependencies built in before native packing.");
            var build = new AssetBundleBuild { assetBundleName = BundleName, assetNames = assets };
            var manifest = BuildPipeline.BuildAssetBundles(output, new[] { build },
                BuildAssetBundleOptions.ChunkBasedCompression,
                BuildTarget.StandaloneWindows64);
            if (!manifest || !manifest.GetAllAssetBundles().SequenceEqual(new[] { BundleName })
                || manifest.GetAllDependencies(BundleName).Length != 0 || !File.Exists(BundleManifestPath))
                throw new BuildFailedException("The native resource pack has unexpected bundle dependencies.");
            string file = Path.Combine(output, BundleName);
            var bundle = AssetBundle.LoadFromFile(file);
            if (!bundle) throw new BuildFailedException("The native Windows resource pack cannot be loaded.");
            try {
                var names = new HashSet<string>(bundle.GetAllAssetNames(), StringComparer.Ordinal);
                if (assets.Any(path => !names.Contains(path.ToLowerInvariant())))
                    throw new BuildFailedException("A declared native resource is absent from the Windows pack.");
            }
            finally { bundle.Unload(true); }
            var index = new NativeResourcePackManifest { format = 1, unityVersion = Application.unityVersion,
                sourceCommit = ReadCommit(), bundles = new[] { new NativeResourceBundle { name = BundleName, file = BundleName,
                    bytes = new FileInfo(file).Length, sha256 = NativeResourcePackScope.DigestFile(file), dependencies = Array.Empty<string>() } },
                resources = assets.Select(path => new NativeResourceEntry { resource = ResourceName(path), bundle = BundleName,
                    asset = path.ToLowerInvariant(), sourceGuid = AssetDatabase.AssetPathToGUID(path) }).ToArray() };
            if (index.resources.Select(row => row.resource).Distinct(StringComparer.OrdinalIgnoreCase).Count() != assets.Length)
                throw new BuildFailedException("The native resource scope has ambiguous lookup names.");
            File.WriteAllText(Path.Combine(output, NativeResourcePackScope.IndexFileName), JsonUtility.ToJson(index), new UTF8Encoding(false));
            Debug.Log("[Native resources] Windows pack verified: " + assets.Length + " resources; " + plan.shared.Length + " shared assets remain built in.");
        }

        private string ReadCommit()
        {
            // Snapshot receipts are compact JSON; their large file inventory
            // follows this small header on the same line.
            using var reader = File.OpenText(Path.Combine(workspace, "committed-source-snapshot.json"));
            var header = new char[8192];
            int length = reader.ReadBlock(header, 0, header.Length);
            var match = Regex.Match(new string(header, 0, length), "\"commit\"\\s*:\\s*\"([0-9a-f]{40})\"");
            if (match.Success) return match.Groups[1].Value;
            throw new BuildFailedException("The committed native resource input identity is missing.");
        }

        private static string Fingerprint(IEnumerable<string> paths)
        {
            using var sha = SHA256.Create();
            foreach (string path in paths.OrderBy(path => path, StringComparer.Ordinal)) {
                byte[] row = Encoding.UTF8.GetBytes(path + "\n" + AssetDatabase.GetAssetDependencyHash(path) + "\n");
                sha.TransformBlock(row, 0, row.Length, row, 0);
            }
            sha.TransformFinalBlock(Array.Empty<byte>(), 0, 0);
            return BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant();
        }
        private static string ResourceName(string path)
        {
            string relative = path.Substring(path.LastIndexOf("/Resources/", StringComparison.Ordinal) + "/Resources/".Length);
            string extension = Path.GetExtension(relative);
            return relative.Substring(0, relative.Length - extension.Length);
        }

        internal static string[] AmbiguousResourceRoots(IEnumerable<string> files)
            => files.Where(path => path.Contains("/Resources/") && !path.Contains("/Editor/"))
                .GroupBy(ResourceName, StringComparer.OrdinalIgnoreCase).Where(group => group.Count() > 1)
                .SelectMany(group => group).ToArray();

        public void ExcludeFromPlayer()
        {
            if (state != null) throw new InvalidOperationException("Native resources are already staged.");
            state = new State { project = project, assets = assets,
                staging = Path.Combine(workspace, "NativeResourceStage-" + Guid.NewGuid().ToString("N")),
                marker = Path.Combine(Application.dataPath, "__ZjcsNativeResourceBuild_" + Guid.NewGuid().ToString("N")) };
            File.WriteAllText(statePath, JsonUtility.ToJson(state), new UTF8Encoding(false));
            AssetDatabase.DisallowAutoRefresh();
            try {
                foreach (string asset in assets) {
                    MoveToStage(asset); MoveToStage(asset + ".meta");
                }
                string marker = Path.Combine(state.marker, "Resources", NativeResourcePackScope.RequirementResource + ".json");
                Directory.CreateDirectory(Path.GetDirectoryName(marker));
                File.WriteAllText(marker, JsonUtility.ToJson(new NativeResourcePackRequirement {
                    indexSha256 = NativeResourcePackScope.DigestFile(Path.Combine(output, NativeResourcePackScope.IndexFileName)) }), new UTF8Encoding(false));
            }
            finally { AssetDatabase.AllowAutoRefresh(); }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }
        private void MoveToStage(string relative)
        {
            string original = CheckPath(project, Path.Combine(project, relative));
            string target = CheckPath(workspace, Path.Combine(state.staging, relative));
            if (!File.Exists(original)) throw new BuildFailedException("Native input is missing before staging: " + relative);
            Directory.CreateDirectory(Path.GetDirectoryName(target)); File.Move(original, target);
        }

        public void Deliver(string executable)
        {
            string destination = Path.Combine(Path.GetDirectoryName(executable), Path.GetFileNameWithoutExtension(executable)
                + "_Data", "StreamingAssets", NativeResourcePackScope.DirectoryName);
            Directory.CreateDirectory(destination);
            foreach (string name in new[] { BundleName, NativeResourcePackScope.IndexFileName }) {
                string from = Path.Combine(output, name), target = Path.Combine(destination, name);
                File.Copy(from, target, true);
                if (NativeResourcePackScope.DigestFile(from) != NativeResourcePackScope.DigestFile(target))
                    throw new BuildFailedException("The delivered native resource pack differs: " + name);
            }
        }

        public void Dispose()
        {
            if (state != null) { RestoreState(state); state = null; }
        }
        private void RestoreState(State saved)
        {
            if (saved == null || saved.project != project || saved.assets == null)
                throw new BuildFailedException("The interrupted native resource stage belongs to another project.");
            CheckPath(workspace, saved.staging);
            if (string.IsNullOrEmpty(saved.marker)
                || !Path.GetFullPath(Path.GetDirectoryName(saved.marker)).Equals(Path.GetFullPath(Application.dataPath), StringComparison.OrdinalIgnoreCase)
                || !Path.GetFileName(saved.marker).StartsWith("__ZjcsNativeResourceBuild_", StringComparison.Ordinal))
                throw new BuildFailedException("The temporary native resource marker is outside its owned directory.");
            AssetDatabase.DisallowAutoRefresh();
            try {
                foreach (string asset in saved.assets) {
                    if (!asset.StartsWith(Scope, StringComparison.Ordinal)) throw new BuildFailedException("Unexpected native stage member.");
                    RestoreFile(asset); RestoreFile(asset + ".meta");
                }
                if (Directory.Exists(saved.staging)) {
                    CheckTree(saved.staging); Directory.Delete(saved.staging, true);
                }
                if (Directory.Exists(saved.marker)) {
                    CheckTree(saved.marker); Directory.Delete(saved.marker, true);
                }
                if (File.Exists(saved.marker + ".meta")) File.Delete(CheckPath(workspace, saved.marker + ".meta"));
                File.Delete(statePath);
            }
            finally { AssetDatabase.AllowAutoRefresh(); }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            void RestoreFile(string relative)
            {
                string from = CheckPath(workspace, Path.Combine(saved.staging, relative));
                string target = CheckPath(project, Path.Combine(project, relative));
                if (!File.Exists(from)) {
                    if (!File.Exists(target)) throw new BuildFailedException("The native stage input is absent: " + relative);
                    return;
                }
                if (File.Exists(target)) throw new BuildFailedException("Preserve the changed native stage input before recovery: " + target);
                Directory.CreateDirectory(Path.GetDirectoryName(target)); File.Move(from, target);
            }
        }

        private static string CheckPath(string root, string path)
        {
            string full = Path.GetFullPath(path), parent = Path.GetFullPath(root);
            if (!full.StartsWith(parent + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new BuildFailedException("Native resource path escapes its owned workspace: " + full);
            for (string current = full; current != null && current.Length >= parent.Length; current = Path.GetDirectoryName(current))
                if ((File.Exists(current) || Directory.Exists(current)) && (File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                    throw new BuildFailedException("Native resource staging does not accept reparse points: " + current);
            return full;
        }
        private void CheckTree(string root)
        {
            CheckPath(workspace, root);
            foreach (string path in Directory.EnumerateFileSystemEntries(root)) {
                CheckPath(workspace, path);
                if (Directory.Exists(path)) CheckTree(path);
            }
        }
    }
}
