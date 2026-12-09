using System;
using System.Collections;
using System.IO;
using System.Linq;
using Spine.Unity;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StorySourceFade;
using Zjcs.Presentation.World;

public static class Map10ChickModelValidation
{
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    public static IEnumerator Check()
    {
        var prefab = Resources.Load<GameObject>("Map10/Native/Chick/8417-root");
        var assets = Resources.Load<NativeSpinePrefabAssets>("Map10/Native/Chick/8417-model");
        Require(prefab && assets && assets.Prefab == prefab.transform.Find("8417_view").gameObject,
            "The model resource points to the selected current root's actual embedded display");
        Require(prefab.GetComponentsInChildren<Transform>(true).All(t => t.GetComponents<Component>().All(c => c)),
            "Every original chick root/view component has its real migrated script");
        var driver = prefab.GetComponentInChildren<ECViewDriver>(true);
        Require(driver, "The current root retains its actual view driver");
        Require(!UnityEditor.SerializationUtility.HasManagedReferencesWithMissingTypes(driver),
            "Every original nested managed view and story operation resolves its migrated type");
        var references = new SerializedObject(driver).FindProperty("mECViews");
        Require(references.isArray && references.arraySize > 0, "The current chick retains its original managed views");
        for (int i = 0; i < references.arraySize; i++)
            Require(references.GetArrayElementAtIndex(i).managedReferenceValue != null, "The current chick managed view deserializes");

        var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        Require(pipeline, "The shared native map render pipeline is available");
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("Native chick global light").AddComponent<Light2D>();
        light.lightType = Light2D.LightType.Global; light.intensity = 1;
        var camera = new GameObject("Actual chick render camera").AddComponent<Camera>();
        camera.orthographic = true; camera.orthographicSize = 2;
        camera.transform.position = new Vector3(0, 0, -10);
        camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.black;
        camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        var target = new RenderTexture(608, 1080, 24); target.Create(); camera.targetTexture = target;
        var host = new GameObject("Current original chick native model");
        var model = host.AddComponent<OfficialNativeMapNpcModel>();
        model.Initialize("Map10/Native/Chick/8417-model");
        float deadline = Time.realtimeSinceStartup + 30;
        while (!model.IsReady) { Require(Time.realtimeSinceStartup < deadline, "The actual chick skeleton initializes"); yield return null; }
        yield return null; yield return new WaitForEndOfFrame();
        var skeleton = host.GetComponentInChildren<SkeletonMecanim>(true);
        var animator = host.GetComponentInChildren<Animator>(true);
        Require(skeleton && animator && host.GetComponentsInChildren<OfficialMap10MonsterView>(true).Length == 0,
            "Actual native skeleton and Mecanim replace the legacy static/baked model");
        var renderers = host.GetComponentsInChildren<MeshRenderer>(true);
        deadline = Time.realtimeSinceStartup + 30;
        while (renderers.Length == 0 || !renderers.All(r => r.sharedMaterials.All(m => m && m.shader && m.shader.isSupported
            && m.shader.name != "Hidden/InternalErrorShader" && m.mainTexture && !m.mainTexture.name.Contains("placeholder"))))
        {
            Require(Time.realtimeSinceStartup < deadline,
                "The actual chick resolves source material dependencies: " + string.Join(";", renderers.SelectMany(r => r.sharedMaterials)
                    .Select(m => !m ? "null" : m.name + "/" + m.shader?.name + "/" + (m.mainTexture ? m.mainTexture.name : "no-texture"))));
            camera.Render();
            yield return null;
        }
        Bounds bounds = renderers[0].bounds;
        foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
        camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, -10);
        camera.orthographicSize = Mathf.Max(.4f, bounds.extents.y, bounds.extents.x / (608f / 1080)) * 1.5f;
        Capture(camera, target, "chick-native-idle.png");
        var before = host.GetComponentsInChildren<MeshFilter>(true).SelectMany(f => f.sharedMesh.vertices).ToArray();
        var scope = MainlineStoryPlayableScope.AttachTo(host);
        bool originalRun = animator.GetBool("run");
        var playable = scope.Play(Resources.Load<GameObject>("Map10/NativeStoryPlayables/8417_run"), animator.gameObject, animator.gameObject);
        yield return new WaitForSeconds(.3f); yield return new WaitForEndOfFrame();
        Require(playable && animator.GetBool("run"), "The original sequence drives the actual chick Animator");
        var after = host.GetComponentsInChildren<MeshFilter>(true).SelectMany(f => f.sharedMesh.vertices).ToArray();
        Require(before.Length > 0 && after.Length > 0 && (before.Length != after.Length
            || before.Where((p, index) => Vector3.Distance(p, after[index]) > .0001f).Any()),
            "The actual original chick mesh changes under its run animation");
        Capture(camera, target, "chick-native-run.png");
        playable.Stop(true); yield return null;
        Require(animator.GetBool("run") == originalRun, "Stopping the source sequence restores the actual chick Animator");
        var fade = host.GetComponentInChildren<SpriteRendererList>(true);
        Require(fade, "The actual authored model retains its original fading component");
        Require(fade.FadeInCompleteActiveGO.All(go => go && go.scene.IsValid() && !EditorUtility.IsPersistent(go)),
            "Every model fade dependency refers to its actual scene clone");
        var nativeFade = skeleton.gameObject.AddComponent<NativeSpineActorFadeRenderer>();
        var nativeFadeBinding = new SerializedObject(nativeFade);
        nativeFadeBinding.FindProperty("source").objectReferenceValue = skeleton;
        nativeFadeBinding.ApplyModifiedPropertiesWithoutUndo();
        fade.SkeletonRenderer = nativeFade;
        Require(fade.SkeletonRenderer, "The original fade state machine resolves the actual native color boundary");
        fade.Alpha = .37f;
        Require(Mathf.Abs(skeleton.Skeleton.A - .37f) < .00001f, "Original alpha operations reach the actual SDK skeleton");
        fade.FadeOut(.1f, false);
        yield return new WaitForSeconds(.2f);
        Require(skeleton.Skeleton.A == 0, "The original fade coroutine reaches transparent on the actual chick");
        fade.ImmediateFadeIn(false);
        Require(skeleton.Skeleton.A == 1, "The original immediate fade-in restores the actual chick");
        scope.Dispose();
        UnityEngine.Object.Destroy(host); UnityEngine.Object.Destroy(light.gameObject); UnityEngine.Object.Destroy(camera.gameObject);
        target.Release(); UnityEngine.Object.Destroy(target);
        yield return null; yield return null;
        Debug.Log("MAP10_CHICK_NATIVE_MODEL_AND_RUN_PASSED");
    }
    static void Capture(Camera camera, RenderTexture target, string file)
    {
        camera.Render(); var previous = RenderTexture.active; RenderTexture.active = target;
        var texture = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
        try
        {
            texture.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); texture.Apply();
            Require(texture.GetPixels32().Count(p => Mathf.Max(p.r, p.g, p.b) - Mathf.Min(p.r, p.g, p.b) > 30) > 30,
                "The actual chick contributes colored pixels to its native render");
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), file), texture.EncodeToPNG());
        }
        finally { RenderTexture.active = previous; UnityEngine.Object.Destroy(texture); }
    }
}
