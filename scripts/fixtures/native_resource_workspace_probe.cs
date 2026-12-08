using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;
using Zjcs.Editor.NativeResourcePacks;

public static class NativeResourceWorkspaceProbe
{
    private static int checks;
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
        checks++;
    }

    private static IDisposable Open(string workspace)
    {
        try {
            return (IDisposable)Activator.CreateInstance(typeof(NativeResourcePackBuild),
                BindingFlags.Instance | BindingFlags.NonPublic, null, new object[] { workspace }, null);
        }
        catch (TargetInvocationException error) { throw error.InnerException ?? error; }
    }

    private static void Reject(string workspace)
    {
        try { using (Open(workspace)) { } }
        catch (BuildFailedException) { checks++; return; }
        throw new InvalidOperationException("Unowned or mismatched source workspace was accepted.");
    }

    public static void Run()
    {
        string workspace = Environment.GetEnvironmentVariable("ZJCS_BUILD_WORKSPACE");
        string launch = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        Require(!string.IsNullOrEmpty(workspace) && workspace != launch,
            "The isolated worker must retain separate build and log workspaces.");
        Require(NativeResourcePackBuild.WorkspaceFromEnvironment() == workspace,
            "Build and recovery must select the committed source workspace.");
        string marker = Path.Combine(workspace, ".zjcs-release.json");
        string receipt = Path.Combine(workspace, "committed-source-snapshot.json");
        using (Open(workspace)) { checks++; }
        File.Move(marker, marker + ".probe-backup");
        try { Reject(workspace); }
        finally { File.Move(marker + ".probe-backup", marker); }
        File.Move(receipt, receipt + ".probe-backup");
        try { Reject(workspace); }
        finally { File.Move(receipt + ".probe-backup", receipt); }
        Reject(launch);
        File.Move(marker, Path.Combine(workspace, ".zjcs-validation.json"));
        try { using (Open(workspace)) { checks++; } }
        finally { File.Move(Path.Combine(workspace, ".zjcs-validation.json"), marker); }
        Environment.SetEnvironmentVariable("ZJCS_BUILD_WORKSPACE", null);
        Require(NativeResourcePackBuild.WorkspaceFromEnvironment() == launch,
            "Standalone validation must retain its original workspace fallback.");
        NativeResourcePackBuild.RecoverInterruptedBuild();
        File.WriteAllText(Path.Combine(launch, "probe-checks.txt"), checks.ToString());
        Debug.Log("NATIVE_RESOURCE_WORKSPACE_PROBE_PASSED: " + checks);
    }
}
