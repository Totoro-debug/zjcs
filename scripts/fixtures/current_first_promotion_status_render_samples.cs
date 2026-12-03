using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.StoryPlayables;

public sealed class CurrentFirstPromotionStatusRenderSamples : IDisposable
{
    static bool configured;
    readonly string imagePath;
    readonly int previousCaptureFramerate;
    Camera camera;
    RenderTexture target;
    public int VisiblePixels { get; private set; }
    public int RendererSamples { get; private set; }
    public int Samples { get; private set; }
    public HashSet<Renderer> ExcludedRenderers { get; } = new HashSet<Renderer>();
    public CurrentFirstPromotionStatusRenderSamples(string work, int id)
    {
        imagePath = Path.Combine(work, id + ".png");
        previousCaptureFramerate = Time.captureFramerate;
        Time.captureFramerate = 50;
    }

    public static int RequiredFrames(IEnumerable<GameObject> prefabs)
    {
        float last = 0;
        foreach (var prefab in prefabs)
            foreach (var playable in prefab.GetComponentsInChildren<MyPlayable>(true))
                last = Mathf.Max(last, LastStart(playable, new HashSet<MyPlayable>()));
        int frames = Mathf.Max(30, Mathf.CeilToInt((last + .65f) / .02f));
        if (frames > 1500) throw new InvalidOperationException("Native status schedule needs a separately bounded validation: " + last);
        return frames;
    }
    static float LastStart(MyPlayable playable, HashSet<MyPlayable> path)
    {
        if (!playable) return 0;
        if (!path.Add(playable)) throw new InvalidOperationException("Cyclic native playable sequence requires review");
        float result = 0;
        if (playable.myTriggerList != null)
            foreach (var trigger in playable.myTriggerList)
                if (trigger != null) result = Mathf.Max(result, trigger.myTime);
        if (playable is MyPlayableSequence sequence && sequence.myPlayables != null)
            foreach (var child in sequence.myPlayables)
            {
                if (child == null || !child.myPlayable || !float.IsFinite(child.myTime) || child.myTime < 0)
                    throw new InvalidOperationException("Invalid native playable schedule");
                result = Mathf.Max(result, child.myTime + LastStart(child.myPlayable, path));
            }
        path.Remove(playable);
        if (!float.IsFinite(playable.mySpeed) || playable.mySpeed <= 0)
            throw new InvalidOperationException("Native playable clock requires review");
        return result / Mathf.Min(1, playable.mySpeed);
    }
    public void Sample(params Transform[] roots)
    {
        var renderers = roots.SelectMany(root => root.GetComponentsInChildren<Renderer>())
            .Where(r => r.enabled && !ExcludedRenderers.Contains(r)).Distinct().ToArray();
        if (renderers.Length == 0) return;
        RendererSamples++;
        Bounds bounds = renderers[0].bounds;
        foreach (var renderer in renderers) bounds.Encapsulate(renderer.bounds);
        if (!float.IsFinite(bounds.center.x) || !float.IsFinite(bounds.center.y) ||
            !float.IsFinite(bounds.size.x) || !float.IsFinite(bounds.size.y))
            throw new InvalidOperationException("Nonfinite native renderer bounds");
        if (!configured)
        {
            const string folder = "Assets/Official/World/Map/13/NativePipeline";
            foreach (string guid in AssetDatabase.FindAssets("t:ScriptableObject", new[] { folder }))
                foreach (var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))
                    if (asset is ScriptableObject)
                        ResourceReloader.ReloadAllNullIn(asset, "Packages/com.unity.render-pipelines.universal");
            GraphicsSettings.renderPipelineAsset = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(folder + "/UniversalRenderPipeline.asset");
            if (!GraphicsSettings.renderPipelineAsset) throw new InvalidOperationException("Original validation renderer unavailable");
            configured = true;
        }
        if (!camera)
        {
            camera = new GameObject("Native status capture camera").AddComponent<Camera>();
            camera.orthographic = true; camera.farClipPlane = 300;
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.black;
            target = new RenderTexture(512, 512, 24); target.Create(); camera.targetTexture = target;
        }
        camera.orthographicSize = Mathf.Max(bounds.size.x, bounds.size.y) * .65f + .2f;
        camera.transform.position = bounds.center - new Vector3(0, 0, 100);
        RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var previous = RenderTexture.active; RenderTexture.active = target;
        var image = new Texture2D(512, 512, TextureFormat.RGBA32, false);
        try
        {
            image.ReadPixels(new Rect(0, 0, 512, 512), 0, 0); image.Apply();
            int visible = image.GetPixels32().Count(p => p.r > 8 || p.g > 8 || p.b > 8);
            Samples++;
            if (visible > VisiblePixels)
            {
                VisiblePixels = visible;
                File.WriteAllBytes(imagePath, image.EncodeToPNG());
            }
        }
        finally { RenderTexture.active = previous; UnityEngine.Object.Destroy(image); }
    }
    public void Dispose()
    {
        Time.captureFramerate = previousCaptureFramerate;
        if (camera) { camera.targetTexture = null; UnityEngine.Object.Destroy(camera.gameObject); }
        if (target) { target.Release(); UnityEngine.Object.Destroy(target); }
    }
}
