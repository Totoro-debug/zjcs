using System;
using System.IO;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

public static class ChangedShaderFormatValidation
{
    [Serializable] sealed class Cases { public Case[] cases; }
    [Serializable] sealed class Case { public string path, material, baseline; }
    [Serializable] sealed class Result { public bool passed; public string error; public int rendered_cases; public Sample[] samples; }
    [Serializable] sealed class Sample { public string shader, image; public int visible_pixels; public float mean_difference; }
    const string Key = "Zjcs.ChangedShaderFormats";
    static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    static Cases data;
    static List<Sample> samples;
    static SpriteRenderer renderer;
    static Camera camera;
    static RenderTexture target;
    static Material material;
    static Sprite sprite;
    static int index, mode, tint, frame;
    static Color32[] baseline;
    static bool started;

    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 180);
        Hook();
        EditorApplication.isPlaying = true;
    }

    [InitializeOnLoadMethod] static void Restore() { if (SessionState.GetBool(Key, false)) Hook(); }
    static void Hook() { EditorApplication.update -= Tick; EditorApplication.update += Tick; }
    static void Tick()
    {
        try
        {
            if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", 0))
                throw new InvalidDataException("Shader render validation timed out.");
            if (!EditorApplication.isPlaying || EditorApplication.isCompiling) return;
            if (!started) { Begin(); started = true; Select(); return; }
            if (Time.frameCount - frame < 12) return;
            Capture();
        }
        catch (Exception error) { Finish(error.ToString()); }
    }

    static void Begin()
    {
        Application.runInBackground = true;
        AudioListener.pause = true;
        data = JsonUtility.FromJson<Cases>(File.ReadAllText(Path.Combine(Work, "shader-cases.json")));
        samples = new List<Sample>();
        var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(File.ReadAllText(Path.Combine(Work, "sprite-texture-path.txt")).Trim());
        if (!texture) throw new InvalidDataException("Actual element-feedback texture is missing.");
        sprite = Sprite.Create(texture, new Rect(0, 0, texture.width, texture.height), new Vector2(.5f, .5f), 100);
        renderer = new GameObject("Actual material sprite workflow").AddComponent<SpriteRenderer>();
        renderer.sprite = sprite;
        camera = new GameObject("Offscreen native pipeline camera").AddComponent<Camera>();
        camera.transform.position = new Vector3(0, 0, -10);
        camera.orthographic = true;
        camera.orthographicSize = Mathf.Max(sprite.bounds.size.x, sprite.bounds.size.y) * .55f;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.03125f, .046875f, .0625f, 1);
        camera.allowHDR = false; camera.allowMSAA = false;
        var extra = camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        extra.SetRenderer(0); extra.renderPostProcessing = false;
        target = new RenderTexture(256, 256, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
        target.Create(); camera.targetTexture = target;
        var light = new GameObject("Native 2D global lighting").AddComponent<Light2D>();
        light.lightType = Light2D.LightType.Global;
        light.color = Color.white; light.intensity = 1;
    }

    static void Select()
    {
        if (material) Object.DestroyImmediate(material);
        var row = data.cases[index];
        var actual = AssetDatabase.LoadAssetAtPath<Material>(row.material);
        var shader = AssetDatabase.LoadAssetAtPath<Shader>(mode == 0 ? row.baseline : row.path.Substring(6));
        if (!actual || !shader || ShaderUtil.ShaderHasError(shader)) throw new InvalidDataException("Actual material/shader did not import: " + row.path);
        material = new Material(actual); material.shader = shader;
        renderer.sharedMaterial = material;
        renderer.color = tint == 0 ? Color.white : new Color(.6f, .8f, 1, .7f);
        frame = Time.frameCount;
    }

    static void Capture()
    {
        var previous = RenderTexture.active; RenderTexture.active = target;
        var image = new Texture2D(256, 256, TextureFormat.RGBA32, false, true);
        image.ReadPixels(new Rect(0, 0, 256, 256), 0, 0); image.Apply();
        var pixels = image.GetPixels32(); RenderTexture.active = previous;
        string file = "case-" + index + "-tint-" + tint + "-" + (mode == 0 ? "baseline" : "current") + ".png";
        File.WriteAllBytes(Path.Combine(Work, file), image.EncodeToPNG());
        Object.DestroyImmediate(image);
        if (mode == 0) { baseline = pixels; mode = 1; Select(); return; }
        long difference = 0; int visible = 0, pink = 0;
        for (int i = 0; i < pixels.Length; i++)
        {
            var a = pixels[i]; var b = baseline[i];
            difference += Math.Abs(a.r - b.r) + Math.Abs(a.g - b.g) + Math.Abs(a.b - b.b);
            if (Math.Abs(a.r - pixels[0].r) + Math.Abs(a.g - pixels[0].g) + Math.Abs(a.b - pixels[0].b) > 12) visible++;
            if (a.r > 230 && a.b > 230 && a.g < 25) pink++;
        }
        float mean = difference / (float)(pixels.Length * 3);
        samples.Add(new Sample { shader = data.cases[index].path, image = file, visible_pixels = visible, mean_difference = mean });
        if (visible < 100 || pink > pixels.Length / 2) throw new InvalidDataException("Converted shader did not draw actual sprite/material: " + file);
        if (mean > 5) throw new InvalidDataException("Changed shader appearance differs from the established primary pass: " + file + " mean=" + mean);
        mode = 0; tint++;
        if (tint == 2) { tint = 0; index++; }
        if (index == data.cases.Length) { Finish(null); return; }
        Select();
    }

    static void Finish(string error)
    {
        SessionState.SetBool(Key, false); EditorApplication.update -= Tick;
        File.WriteAllText(Path.Combine(Work, "shader-render-result.json"), JsonUtility.ToJson(new Result { passed = error == null, error = error, rendered_cases = samples == null ? 0 : samples.Count, samples = samples == null ? new Sample[0] : samples.ToArray() }, true));
        if (error != null) Debug.LogError(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}
