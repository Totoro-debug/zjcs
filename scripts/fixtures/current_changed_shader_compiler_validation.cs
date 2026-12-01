using System;
using System.IO;
using UnityEditor;
using UnityEditor.Rendering;
using UnityEngine;

public static class ChangedShaderCompilerValidation
{
    [Serializable] sealed class Input { public Case[] cases; }
    [Serializable] sealed class Case { public string path; public Program[] programs; }
    [Serializable] sealed class Program { public int pass_index; public string[] keywords; }
    [Serializable] sealed class Result { public bool passed; public int compiled_gpu_stages; public string error; }
    public static void Run()
    {
        var work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        int count = 0; string failure = null;
        bool previous = ShaderUtil.allowAsyncCompilation;
        try
        {
            ShaderUtil.allowAsyncCompilation = false;
            var input = JsonUtility.FromJson<Input>(File.ReadAllText(Path.Combine(work, "shader-compile-cases.json")));
            foreach (var row in input.cases)
            {
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(row.path);
                if (!shader) throw new InvalidDataException("Current shader did not import: " + row.path);
                var source = ShaderUtil.GetShaderData(shader).GetSubshader(0);
                foreach (var program in row.programs)
                    foreach (var stage in new[] { ShaderType.Vertex, ShaderType.Fragment })
                    {
                        var result = source.GetPass(program.pass_index).CompileVariant(stage, program.keywords,
                            ShaderCompilerPlatform.D3D, BuildTarget.StandaloneWindows64);
                        if (!result.Success) throw new InvalidDataException("Current shader program did not compile: "
                            + row.path + " pass=" + program.pass_index + " stage=" + stage + " keywords=" + string.Join(",", program.keywords));
                        count++;
                    }
                if (ShaderUtil.ShaderHasError(shader)) throw new InvalidDataException("Current shader has compiler errors: " + row.path);
            }
        }
        catch (Exception error) { failure = error.ToString(); }
        finally { ShaderUtil.allowAsyncCompilation = previous; }
        File.WriteAllText(Path.Combine(work, "shader-compile-result.json"), JsonUtility.ToJson(new Result
            { passed = failure == null, compiled_gpu_stages = count, error = failure }, true));
        if (failure != null) Debug.LogError(failure);
        EditorApplication.Exit(failure == null ? 0 : 1);
    }
}
