using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.ProfessionUI;

public static class CurrentWeaponSharedModelValidation
{
    [Serializable] sealed class Expected { public string manifest, skeleton_sha256, atlas_sha256, previous_payload; public int bones, slots, skins, animations, regions; }
    [Serializable] sealed class ImageResult { public string skin, file; public int visible_pixels, vertices; }
    [Serializable] sealed class Result { public bool passed, previous_source_supported; public string error, manifest, skeleton_sha256, atlas_sha256; public int frames, attachment_samples; public ImageResult[] images; }
    const string Key = "Zjcs.CurrentWeaponSharedModel";
    static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    static bool ready;
    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true); SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
        Hook(); EditorApplication.isPlaying = true;
    }
    [InitializeOnLoadMethod] static void Restore() { if (SessionState.GetBool(Key, false)) Hook(); }
    static void Hook() { EditorApplication.update -= Tick; EditorApplication.update += Tick; }
    static void Tick()
    {
        if (ready) return;
        try
        {
            if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", 0)) throw new TimeoutException("Shared model validation timed out.");
            if (!EditorApplication.isPlaying || EditorApplication.isCompiling) return;
            ready = true; Check();
        }
        catch (Exception error) { Finish(new Result { passed = false, error = error.ToString() }); }
    }
    static void Check()
    {
        Application.runInBackground = true; AudioListener.pause = true;
        var expected = JsonUtility.FromJson<Expected>(File.ReadAllText(Path.Combine(Work, "shared-model-expected.json")));
        var catalog = AssetDatabase.LoadAssetAtPath<ProfessionNativeWeaponCatalog>("Assets/Game/Resources/ProfessionUI/weapon-resources.asset");
        Require(catalog && catalog.Model && catalog.Model.SourceManifest == expected.manifest, "Explicit carrier source binding");
        var data = catalog.Model.Data;
        Require(ReferenceEquals(data, catalog.Model.Data) && data.Manifest == expected.manifest && data.Sex == "primary-weapon", "Actual carrier load/cache identity");
        Require(data.BoneCount == expected.bones && data.SlotCount == expected.slots && data.SkinCount == expected.skins && data.AnimationCount == expected.animations && data.AtlasRegionCount == expected.regions, "Full current model and atlas counts");
        Require(data.SkeletonSha256 == expected.skeleton_sha256 && data.AtlasSha256 == expected.atlas_sha256, "Actual decoded current payload identity");
        var previous = ProfessionNativeSkeletonData.Load(File.ReadAllBytes(expected.previous_payload));
        var defaultCarrier = ScriptableObject.CreateInstance<ProfessionNativeSkeletonAsset>();
        Require(defaultCarrier.SourceManifest == previous.Manifest && previous.Sex == "primary-weapon", "Existing carrier source default remains supported");
        UnityEngine.Object.DestroyImmediate(defaultCarrier);
        int frames = 0; var images = new List<ImageResult>();
        foreach (string skin in new[] { "pWeapon_100_G_007", "pWeapon_200_G_007" })
        {
            var state = new ProfessionNativeAppearanceSkeleton(data);
            state.SetSkin(data.SkinCatalog.FindSkin(skin)); state.SetToSetupPose();
            using (var batches = new ProfessionNativeMeshBatches(data.SlotCount))
                foreach (string animation in data.AnimationNames)
                    foreach (float time in new[] { 0f, .5f })
                    {
                        state.EvaluateUnmixedWeaponAnimation(animation, time);
                        batches.Build(state.Pose, state.CreateDrawSlots());
                        Require(batches.Batches.Count == 1 && batches.Batches[0].Mesh.vertexCount > 0, "Current actual weapon mesh");
                        var batch = batches.Batches[0]; var page = catalog.FindPage(batch.Page);
                        Require(page.Main && page.Material && page.Material.mainTexture == page.Main && page.Material.shader.isSupported && !ShaderUtil.ShaderHasError(page.Material.shader), "Installed weapon texture/material binding");
                        if (time == .5f && animation == (skin.Contains("100") ? "100/100_loop" : "200/200_loop")) images.Add(Raster(batch, page.Material, skin));
                        frames++;
                    }
        }
        Require(images.Count == 2 && frames == expected.animations * 4, "Shared sword/staff render coverage");
        int samples = CheckAttachmentDispatch(data);
        Require(samples > 0, "Current attachment timeline boundaries were exercised");
        Finish(new Result { passed = true, previous_source_supported = true, manifest = data.Manifest, skeleton_sha256 = data.SkeletonSha256, atlas_sha256 = data.AtlasSha256, frames = frames, attachment_samples = samples, images = images.ToArray() });
    }
    static int CheckAttachmentDispatch(ProfessionNativeSkeletonData data)
    {
        int samples = 0;
        foreach (string animation in data.AnimationNames)
        {
            if (!data.GetAnimation(animation).TryGetValue("slots", out var value)) continue;
            foreach (var track in (Dictionary<string, object>)value)
            {
                var channels = (Dictionary<string, object>)track.Value;
                if (!channels.TryGetValue("attachment", out var keysValue)) continue;
                var keys = (List<object>)keysValue;
                if (keys.Count < 2) continue;
                int slot = data.FindSlot(track.Key);
                var state = new ProfessionNativeAppearanceSkeleton(data);
                var first = (Dictionary<string, object>)keys[0]; var second = (Dictionary<string, object>)keys[1];
                // Exercise only local timeline dispatch. No skin rendering or
                // physical motion is asserted for this active-bone test state.
                state.Pose.SetSkinBones(Enumerable.Range(0, data.BoneCount).ToArray());
                float start = first.TryGetValue("time", out var t) ? Convert.ToSingle(t) : 0;
                float next = second.TryGetValue("time", out t) ? Convert.ToSingle(t) : 0;
                string setup = state.SetupAttachmentName(slot);
                foreach (var probe in new[] { (start - .000001f, setup), (start, first.TryGetValue("name", out var n) ? (string)n : null), (next, second.TryGetValue("name", out n) ? (string)n : null), (start - .000001f, setup) })
                {
                    state.EvaluateUnmixedWeaponAnimation(animation, probe.Item1);
                    Require(state.SlotPose.Attachment(slot) == probe.Item2, "Official attachment selection before/at keys and after backward sampling: " + animation + "/" + track.Key);
                    samples++;
                }
            }
        }
        return samples;
    }
    static ImageResult Raster(ProfessionNativeMeshBatches.Batch batch, Material material, string skin)
    {
        var bounds = batch.Mesh.bounds; float extent = Mathf.Max(bounds.size.x, bounds.size.y) * .56f;
        Require(extent > 0 && !float.IsNaN(extent), "Finite actual weapon bounds");
        var fit = Matrix4x4.Scale(new Vector3(1 / extent, 1 / extent, 1)) * Matrix4x4.Translate(-bounds.center);
        var target = RenderTexture.GetTemporary(640, 640, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
        var previous = RenderTexture.active; Texture2D image = null;
        try
        {
            using (var commands = new CommandBuffer())
            {
                commands.SetRenderTarget(target); commands.ClearRenderTarget(true, true, Color.clear);
                commands.SetViewProjectionMatrices(Matrix4x4.identity, Matrix4x4.identity);
                commands.DrawMesh(batch.Mesh, fit, material); Graphics.ExecuteCommandBuffer(commands);
            }
            RenderTexture.active = target; image = new Texture2D(640, 640, TextureFormat.RGBA32, false, true);
            image.ReadPixels(new Rect(0, 0, 640, 640), 0, 0); image.Apply();
            int visible = image.GetPixels32().Count(p => p.a > 200);
            Require(visible > 2000, "Visible actual weapon raster");
            string file = "shared-model-" + skin + ".png"; File.WriteAllBytes(Path.Combine(Work, file), image.EncodeToPNG());
            return new ImageResult { skin = skin, file = file, visible_pixels = visible, vertices = batch.Mesh.vertexCount };
        }
        finally { if (image) UnityEngine.Object.DestroyImmediate(image); RenderTexture.active = previous; RenderTexture.ReleaseTemporary(target); }
    }
    static void Require(bool condition, string message) { if (!condition) throw new InvalidDataException(message); }
    static void Finish(Result result)
    {
        SessionState.SetBool(Key, false); EditorApplication.update -= Tick;
        File.WriteAllText(Path.Combine(Work, "shared-model-validation.json"), JsonUtility.ToJson(result, true));
        if (!result.passed) Debug.LogError(result.error);
        EditorApplication.Exit(result.passed ? 0 : 1);
    }
}
