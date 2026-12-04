using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

public static class CurrentPartnerMaterialTextureValidation
{
    [Serializable] private sealed class Input { public string plan_sha256; public Row[] rows; }
    [Serializable] private sealed class Row
    {
        public string path, sha256, guid, rgba_sha256;
        public int width, height, color_space, filter_mode, aniso, wrap_u, wrap_v, wrap_w;
        public float mip_bias;
        public bool is_readable;
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        try
        {
            var input = JsonUtility.FromJson<Input>(File.ReadAllText(Path.Combine(work, "texture-input.json")));
            var montage = new Texture2D(512, 128 * input.rows.Length, TextureFormat.RGBA32, false);
            var frame = new RenderTexture(512, 128, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var previous = RenderTexture.active;
            bool srgb = GL.sRGBWrite;
            int index = 0;
            foreach (var row in input.rows)
            {
                string path = row.path.Substring("unity/".Length);
                Require(Sha(File.ReadAllBytes(path)) == row.sha256, "Current PNG changed: " + path);
                Require(AssetDatabase.AssetPathToGUID(path) == row.guid, "Current PNG GUID changed: " + path);
                var importer = AssetImporter.GetAtPath(path) as TextureImporter;
                Require(importer != null, "Current PNG did not import as a texture: " + path);
                importer.textureType = TextureImporterType.Default;
                importer.textureShape = TextureImporterShape.Texture2D;
                importer.npotScale = TextureImporterNPOTScale.None;
                importer.mipmapEnabled = false;
                importer.alphaIsTransparency = false;
                importer.sRGBTexture = row.color_space == 1;
                importer.textureCompression = TextureImporterCompression.Uncompressed;
                importer.maxTextureSize = Mathf.NextPowerOfTwo(Math.Max(row.width, row.height));
                importer.isReadable = true;
                importer.filterMode = (FilterMode)row.filter_mode;
                importer.anisoLevel = row.aniso;
                importer.mipMapBias = row.mip_bias;
                importer.wrapModeU = (TextureWrapMode)row.wrap_u;
                importer.wrapModeV = (TextureWrapMode)row.wrap_v;
                importer.wrapModeW = (TextureWrapMode)row.wrap_w;
                importer.SaveAndReimport();
                var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                Require(texture && texture.width == row.width && texture.height == row.height, "Current PNG dimensions changed after import: " + path);
                var pixels = texture.GetPixels32();
                var raw = new byte[pixels.Length * 4];
                for (int y = 0; y < row.height; y++)
                for (int x = 0; x < row.width; x++)
                {
                    var p = pixels[(row.height - 1 - y) * row.width + x];
                    int offset = (y * row.width + x) * 4;
                    raw[offset] = p.r; raw[offset + 1] = p.g; raw[offset + 2] = p.b; raw[offset + 3] = p.a;
                }
                Require(Sha(raw) == row.rgba_sha256, "Current PNG pixels changed after import: " + path);
                frame.Create();
                GL.sRGBWrite = false;
                Graphics.Blit(texture, frame);
                RenderTexture.active = frame;
                var rendered = new Texture2D(512, 128, TextureFormat.RGBA32, false);
                rendered.ReadPixels(new Rect(0, 0, 512, 128), 0, 0);
                rendered.Apply(false, false);
                Require(rendered.GetPixels32().Any(p => p.a != 0), "Actual GPU texture sampling is empty: " + path);
                montage.SetPixels32(0, index * 128, 512, 128, rendered.GetPixels32());
                UnityEngine.Object.DestroyImmediate(rendered);
                importer.isReadable = row.is_readable;
                importer.SaveAndReimport();
                index++;
            }
            GL.sRGBWrite = srgb;
            RenderTexture.active = previous;
            montage.Apply(false, false);
            File.WriteAllBytes(Path.Combine(work, "current-partner-textures.png"), montage.EncodeToPNG());
            File.WriteAllText(Path.Combine(work, "texture-result.json"), "{\"completed\":true,\"plan_sha256\":\"" + input.plan_sha256 + "\",\"textures\":" + index + ",\"native_pixel_hashes\":true,\"gpu_rendered\":true}");
            Debug.Log("CURRENT_PARTNER_TEXTURE_FORMAT_PASS: " + index + " actual imported and GPU sampled native textures.");
            frame.Release(); UnityEngine.Object.DestroyImmediate(frame); UnityEngine.Object.DestroyImmediate(montage);
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
    private static string Sha(byte[] raw) { using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(raw)).Replace("-", "").ToLowerInvariant(); }
    private static void Require(bool value, string message) { if (!value) throw new InvalidDataException(message); }
}
