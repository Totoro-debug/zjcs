using System;
using System.IO;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.NativeResourcePacks;

namespace Zjcs.Editor.NativeResourcePacks
{
    internal static class NativeResourceStageValidation
    {
        // Use the real staging/recovery code against one official input in the
        // isolated snapshot. Recreating the owner exercises interrupted-build recovery.
        public static void Run(string testIndex, Action<string> passed)
        {
            string workspace = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
            string project = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
            if (!project.Equals(Path.Combine(workspace, "source", "unity"), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Staging validation requires its own committed-source snapshot.");
            const string relative = "Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/GameObject/playable_damage_zhendong_only.prefab";
            string original = Path.Combine(project, relative);
            string before = NativeResourcePackScope.DigestFile(original), beforeMeta = NativeResourcePackScope.DigestFile(original + ".meta");
            string output = Path.Combine(workspace, NativeResourcePackScope.DirectoryName);
            Directory.CreateDirectory(output);
            string index = Path.Combine(output, NativeResourcePackScope.IndexFileName);
            byte[] savedIndex = File.Exists(index) ? File.ReadAllBytes(index) : null;
            var constructor = typeof(NativeResourcePackBuild).GetConstructor(BindingFlags.Instance | BindingFlags.NonPublic,
                null, new[] { typeof(string) }, null) ?? throw new MissingMethodException("Native resource owner constructor");
            NativeResourcePackBuild owner = null;
            try {
                File.Copy(testIndex, index, true);
                owner = (NativeResourcePackBuild)constructor.Invoke(new object[] { workspace });
                string commit = (string)typeof(NativeResourcePackBuild).GetMethod("ReadCommit", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(owner, null);
                if (commit.Length != 40) throw new InvalidOperationException("The compact committed-source identity was not read.");
                passed("native input identity is read from the actual compact snapshot receipt");
                typeof(NativeResourcePackBuild).GetField("assets", BindingFlags.Instance | BindingFlags.NonPublic)
                    .SetValue(owner, new[] { relative });
                owner.ExcludeFromPlayer();
                if (File.Exists(original) || File.Exists(original + ".meta"))
                    throw new InvalidOperationException("The declared native input is still included in Player Resources.");
                passed("staging excludes the declared native input and its metadata from built-in Resources");
                string receipt = Path.Combine(workspace, "native-resource-build-state.json");
                if (!File.Exists(receipt)) throw new InvalidOperationException("The interrupted-build recovery receipt is absent.");
                using var recovered = (NativeResourcePackBuild)constructor.Invoke(new object[] { workspace });
                if (NativeResourcePackScope.DigestFile(original) != before || NativeResourcePackScope.DigestFile(original + ".meta") != beforeMeta)
                    throw new InvalidOperationException("Interrupted-build recovery changed the official prefab or GUID metadata.");
                if (File.Exists(receipt)) throw new InvalidOperationException("The completed recovery left a pending receipt.");
                passed("a recreated build owner restores the exact official input and GUID metadata after interruption");
                // The abandoned instance belongs to the simulated interrupted build.
                owner = null;
            }
            finally {
                owner?.Dispose();
                if (savedIndex == null) { if (File.Exists(index)) File.Delete(index); }
                else File.WriteAllBytes(index, savedIndex);
            }
        }
    }
}
