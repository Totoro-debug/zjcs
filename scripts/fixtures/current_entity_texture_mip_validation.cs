using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

public static class CurrentEntityTextureMipValidation
{
    [Serializable] sealed class Expected
    {
        public string path, pixelsSha256;
        public int width, height, format, mips, filter, wrapU, wrapV, wrapW, aniso;
        public float mipBias;
        public bool readable;
    }
    [Serializable] sealed class Result { public bool passed; public string error; public int pixels, mipCount; }
    static string Hash(byte[] value) => BitConverter.ToString(SHA256.Create().ComputeHash(value)).Replace("-", "").ToLowerInvariant();
    static void Require(bool condition, string message) { if (!condition) throw new InvalidDataException(message); }
    public static void Run()
    {
        var result = new Result();
        string work = Environment.GetEnvironmentVariable("ZJCS_ENTITY_TEXTURE_VALIDATION_DIR");
        try
        {
            var expected = JsonUtility.FromJson<Expected>(File.ReadAllText(Path.Combine(work, "changed-texture-expected.json")));
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(expected.path);
            Require(texture && texture.width == expected.width && texture.height == expected.height
                && (int)texture.format == expected.format && texture.mipmapCount == expected.mips,
                "Current texture format, dimensions or mip count differ from the original source");
            Require(texture.isReadable == expected.readable && (int)texture.filterMode == expected.filter
                && (int)texture.wrapModeU == expected.wrapU && (int)texture.wrapModeV == expected.wrapV
                && (int)texture.wrapModeW == expected.wrapW && texture.anisoLevel == expected.aniso
                && Math.Abs(texture.mipMapBias - expected.mipBias) < .000001f, "Current texture sampler differs");
            var upload = AsyncGPUReadback.Request(texture, 0);
            upload.WaitForCompletion();
            Require(!upload.hasError && Hash(upload.GetData<byte>().ToArray()) == expected.pixelsSha256,
                "Current texture GPU upload differs from the decoded official mip");
            var target = RenderTexture.GetTemporary(expected.width, expected.height, 0, RenderTextureFormat.ARGB32);
            Graphics.Blit(texture, target);
            var output = AsyncGPUReadback.Request(target, 0, TextureFormat.RGBA32);
            output.WaitForCompletion();
            Require(!output.hasError, "Current texture rendering failed");
            var pixels = output.GetData<Color32>().ToArray();
            Require(pixels.Any(pixel => pixel.r > 8 || pixel.g > 8 || pixel.b > 8), "Current texture rendered an empty image");
            var image = new Texture2D(expected.width, expected.height, TextureFormat.RGBA32, false);
            image.SetPixels32(pixels); image.Apply();
            File.WriteAllBytes(Path.Combine(work, "changed-entity-texture-render.png"), image.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(image); RenderTexture.ReleaseTemporary(target);
            result.passed = true; result.pixels = pixels.Length; result.mipCount = texture.mipmapCount;
        }
        catch (Exception error) { result.error = error.ToString(); Debug.LogException(error); }
        File.WriteAllText(Path.Combine(work, "changed-entity-texture-result.json"), JsonUtility.ToJson(result, true));
        EditorApplication.Exit(result.passed ? 0 : 1);
    }
}
