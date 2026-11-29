using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.ProfessionUI;

// Validate the staged source catalog, native geometry and actual GPU texture
// upload. Full-window layout and interaction are separate acceptance flows.
public static class HomeDecorationIconsValidation
{
    [Serializable] sealed class OriginalRect { public float x, y, width, height; }
    [Serializable] sealed class Expected
    {
        public string name, rgba_sha256;
        public OriginalRect rect;
        public Vector2 pivot;
        public Vector4 border;
        public Vector2[] vertices, uv;
        public int[] triangles;
        public float ppu;
        public int width, height, mip_count, filter, aniso, wrapU, wrapV;
    }
    static int checks;
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
        checks++;
    }
    static string Hash(byte[] raw)
    {
        using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(raw)).Replace("-", "").ToLowerInvariant();
    }
    static void Near(float actual, float expected, string message) => Require(Math.Abs(actual - expected) <= 0.000001f, message);
    static void Vector(Vector2 actual, Vector2 expected, string message)
    {
        Near(actual.x, expected.x, message + ".x"); Near(actual.y, expected.y, message + ".y");
    }
    public static void Run()
    {
        try {
            string project = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT"));
            Require(Path.GetFullPath(Application.dataPath).Equals(Path.Combine(project, "Assets"), StringComparison.OrdinalIgnoreCase),
                "Only the owning isolated project");
            string stage = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_DECORATION_NATIVE_STAGE"));
            var proof = JObject.Parse(File.ReadAllText(Path.Combine(stage, "source-manifest.json")));
            Require((string)proof["manifest"] == "911_156995", "The fixed official source");
            foreach (var output in proof["outputs"]) {
                string relative = (string)output["path"];
                Require(relative.StartsWith("unity/Assets/", StringComparison.Ordinal), "Only declared Unity assets");
                string path = Path.GetFullPath(Path.Combine(project, relative.Substring("unity/".Length)));
                Require(path.StartsWith(Path.Combine(project, "Assets") + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
                    && Hash(File.ReadAllBytes(path)) == (string)output["staged"]["sha256"], "Exact staged native asset: " + relative);
            }
            var catalog = Resources.Load<OfflineProfessionImageCatalog>("Home/Decoration/Images");
            Require(catalog != null && catalog.Entries.Length == proof["images"].Count(), "All original dynamic icons bind to the shared loader");
            var loader = new OfflineProfessionImageResourceLoader(catalog);
            Require(SystemInfo.supportsAsyncGPUReadback, "GPU readback requires the quiet graphics-enabled validation launch");
            foreach (var image in proof["images"]) {
                int id = (int)image["item_id"];
                var expected = JsonUtility.FromJson<Expected>(image["decoded"]["expected"].ToString());
                using (var byPath = loader.LoadAsset<Sprite>((string)image["path"]))
                using (var byGuid = loader.LoadAssetByGuid<Sprite>((string)image["asset_guid"])) {
                    var sprite = byPath.Result;
                    Require(byPath.Status == 2 && sprite && sprite == byGuid.Result, "Path/GUID resolve the same original icon: " + id);
                    var texture = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Official/Home/DecorationIcons/" + id + ".texture.asset");
                    Require(texture && sprite.texture == texture && sprite.name == expected.name, "Original sprite identity and texture: " + id);
                    Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(sprite, out string guid, out long localId)
                        && guid == (string)image["pointer"]["guid"] && localId == 21300000, "Exact native sprite object: " + id);
                    Near(sprite.rect.x, expected.rect.x, "rect.x"); Near(sprite.rect.y, expected.rect.y, "rect.y");
                    Near(sprite.rect.width, expected.rect.width, "rect.width"); Near(sprite.rect.height, expected.rect.height, "rect.height");
                    Vector(sprite.pivot, expected.pivot, "pivot"); Near(sprite.pixelsPerUnit, expected.ppu, "PPU");
                    Near(sprite.border.x, expected.border.x, "border.x"); Near(sprite.border.y, expected.border.y, "border.y");
                    Near(sprite.border.z, expected.border.z, "border.z"); Near(sprite.border.w, expected.border.w, "border.w");
                    var vertices = sprite.vertices; var uv = sprite.uv;
                    Require(vertices.Length == expected.vertices.Length && uv.Length == expected.uv.Length, "Original mesh lengths");
                    for (int i = 0; i < vertices.Length; i++) {
                        Vector(vertices[i], expected.vertices[i], "vertex"); Vector(uv[i], expected.uv[i], "UV");
                    }
                    Require(sprite.triangles.Select(value => (int)value).SequenceEqual(expected.triangles), "Original index order");
                    Require(texture.width == expected.width && texture.height == expected.height && texture.mipmapCount == expected.mip_count
                        && texture.format == TextureFormat.RGBA32 && !texture.isReadable, "Original dimensions/mips/readability; native Windows texture");
                    Require((int)texture.filterMode == expected.filter && texture.anisoLevel == expected.aniso
                        && (int)texture.wrapModeU == expected.wrapU && (int)texture.wrapModeV == expected.wrapV, "Original sampler settings");
                    Require(expected.mip_count == 1, "The current icon GPU hash covers its complete mip chain");
                    var request = AsyncGPUReadback.Request(texture, 0, TextureFormat.RGBA32); request.WaitForCompletion();
                    Require(!request.hasError && Hash(request.GetData<byte>().ToArray()) == expected.rgba_sha256,
                        "Exact decoded ASTC RGBA bytes after GPU upload: " + id);
                }
            }
            Debug.Log("HOME_DECORATION_ICONS_CHECKS=" + checks);
            Debug.Log("HOME_DECORATION_ICONS_PASSED"); EditorApplication.Exit(0);
        } catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
