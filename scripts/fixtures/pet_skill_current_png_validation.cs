using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace UnityEngine { public static class Application { public static string dataPath; } }
public sealed class BuildFailedException : Exception { public BuildFailedException(string message) : base(message) {} }

public static class PetSkillCurrentPngValidation
{
    private sealed class SourceFile { public string path, sha256; public long bytes; }
    private sealed class CurrentPngOutput { public string previous_sha256, sha256, meta_sha256; }
    /* ACTUAL_VALIDATE_SOURCE_FILES */
    /* ACTUAL_HASH */

    private static void MustReject(Action action, string reason)
    {
        try { action(); }
        catch (BuildFailedException) { return; }
        throw new Exception(reason);
    }

    public static void Main(string[] args)
    {
        UnityEngine.Application.dataPath = Path.Combine(args[0], "Assets");
        string path = Path.Combine(UnityEngine.Application.dataPath, "Official", "PetSkillUI", "image.png");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        byte[] old = Encoding.UTF8.GetBytes("historical pixels");
        byte[] current = Encoding.UTF8.GetBytes("current pixels");
        byte[] meta = Encoding.UTF8.GetBytes("original importer metadata");
        File.WriteAllBytes(path, old);
        File.WriteAllBytes(path + ".meta", meta);
        var historical = new SourceFile { path="Assets/Official/PetSkillUI/image.png", bytes=old.Length, sha256=Hash(old) };
        var selected = new CurrentPngOutput { previous_sha256=Hash(old), sha256=Hash(current), meta_sha256=Hash(meta) };
        var overrides = new Dictionary<string, CurrentPngOutput> { [historical.path] = selected };
        ValidateSourceFiles(new[] { historical }, "test", overrides);
        File.WriteAllBytes(path, current);
        ValidateSourceFiles(new[] { historical }, "test", overrides);
        MustReject(() => ValidateSourceFiles(new[] { historical }, "test"), "Replacement was accepted without a receipt.");
        File.WriteAllBytes(path, Encoding.UTF8.GetBytes("altered pixels"));
        MustReject(() => ValidateSourceFiles(new[] { historical }, "test", overrides), "Altered pixels were accepted.");
        File.WriteAllBytes(path, current);
        File.WriteAllBytes(path + ".meta", Encoding.UTF8.GetBytes("altered importer metadata"));
        MustReject(() => ValidateSourceFiles(new[] { historical }, "test", overrides), "Altered metadata was accepted.");
        File.WriteAllBytes(path + ".meta", meta);
        selected.previous_sha256 = Hash(current);
        MustReject(() => ValidateSourceFiles(new[] { historical }, "test", overrides), "Unrelated historical identity was accepted.");
        Console.WriteLine("Pet skill historical and current PNG validation boundaries passed.");
    }
}
