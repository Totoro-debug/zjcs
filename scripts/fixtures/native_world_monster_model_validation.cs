using System;
using System.Collections;
using System.IO;
using System.Linq;
using Spine.Unity;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.NativeSpine;
using Zjcs.Presentation.World;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class NativeWorldMonsterModelValidation
{
    const string Active = "Zjcs.NativeWorldMonsterModelValidation";
    static NativeWorldMonsterModelValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Current native world monster validation").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned island validation project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    [Serializable] sealed class Cases { public string Manifest; public ModelCase[] Models; }
    [Serializable] sealed class ModelCase { public int MonsterId, TempEntityId; public string Resource; }
    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            Application.logMessageReceived += Observe;
            var check = Check();
            while (true)
            {
                bool more;
                try { more = check.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return check.Current;
            }
            Application.logMessageReceived -= Observe;
            Debug.Log("CURRENT_NATIVE_WORLD_MONSTER_MODEL_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            string casesPath = Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "island-native-model-cases.json");
            var cases = File.Exists(casesPath) ? JsonUtility.FromJson<Cases>(File.ReadAllText(casesPath)) : new Cases {
                Manifest = "911_156995", Models = new[] { new ModelCase { MonsterId = 3206, TempEntityId = 3206, Resource = "World/Monsters/3206" } } };
            Require(cases != null && cases.Manifest == "911_156995" && cases.Models != null && cases.Models.Length > 0
                && cases.Models.Select(model => model.MonsterId).Distinct().Count() == cases.Models.Length,
                "The native model cases come from one current source with distinct monster identities");
            foreach (var entry in cases.Models)
            {
                var check = CheckModel(entry);
                while (check.MoveNext()) yield return check.Current;
            }
        }
        IEnumerator CheckModel(ModelCase entry)
        {
            var assets = Resources.Load<NativeSpinePrefabAssets>(entry.Resource);
            Require(assets && assets.Prefab && assets.Appearance, "The current native monster prefab and appearance closure are packaged: " + entry.MonsterId);
            Require(assets.Prefab.name == "MonsterModel_" + entry.TempEntityId, "The current monster table resolves its original model identity: " + entry.MonsterId);
            var pipeline = GraphicsSettings.defaultRenderPipeline;
            var qualityPipeline = QualitySettings.renderPipeline;
            var nativePipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(
                "Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
            Require(nativePipeline, "The retained original 2D pipeline is available for the native material");
            GraphicsSettings.defaultRenderPipeline = nativePipeline; QualitySettings.renderPipeline = null;
            // A neutral fixture light exercises the original lit material;
            // production maps supply their own authored lighting and clock.
            var light = new GameObject("Isolated material probe light").AddComponent<Light2D>();
            light.lightType = Light2D.LightType.Global; light.color = Color.white; light.intensity = 1;
            var camera = new GameObject("Isolated native monster capture", typeof(Camera)).GetComponent<Camera>();
            camera.orthographic = true; camera.orthographicSize = 5;
            camera.transform.position = new Vector3(0, 0, -20);
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.clear;
            var parent = new GameObject("Owned native model scope");
            var model = NativeMapModelLease.InstantiateActive(assets, parent.transform);
            var lease = model.GetComponent<NativeMapModelLease>();
            var appearance = lease.Appearance;
            var skeleton = model.GetComponentInChildren<SkeletonMecanim>();
            var animator = skeleton ? skeleton.GetComponent<Animator>() : null;
            Require(model.transform.localScale == assets.Prefab.transform.localScale
                && model.transform.localPosition == assets.Prefab.transform.localPosition
                && model.transform.localRotation == assets.Prefab.transform.localRotation,
                "The full native prefab retains its authored transform without a map-specific scale");
            float deadline = Time.realtimeSinceStartup + 30;
            while (!skeleton || !skeleton.valid || appearance.OpenTextureHandles == 0)
            {
                Require(Time.realtimeSinceStartup < deadline && failure == null, "The original native monster loads its actual skeleton and texture requests: " + failure);
                yield return null;
            }
            Require(animator && animator.runtimeAnimatorController && animator.GetCurrentAnimatorStateInfo(0).fullPathHash != 0,
                "The original native Animator owns the monster's actual Mecanim state");
            float settle = Time.realtimeSinceStartup + 1;
            while (Time.realtimeSinceStartup < settle)
            {
                Require(failure == null, "The native monster runs without a loading failure: " + failure);
                yield return null;
            }
            var renderer = model.GetComponent<MeshRenderer>();
            Debug.Log("CURRENT_NATIVE_WORLD_MONSTER_MESH visible=" + renderer.isVisible
                + " vertices=" + (model.GetComponent<MeshFilter>().sharedMesh ? model.GetComponent<MeshFilter>().sharedMesh.vertexCount : -1)
                + " textures=" + string.Join(",", renderer.sharedMaterials.Select(material => material && material.mainTexture ? material.mainTexture.name : "null")));
            Require(renderer && model.GetComponent<MeshFilter>().sharedMesh.vertexCount > 0
                && renderer.sharedMaterials.All(material => material && material.mainTexture && !material.mainTexture.name.Contains("placeholder")),
                "The actual SDK mesh uses loaded original textures");
            camera.orthographic = true; camera.orthographicSize = Math.Max(renderer.bounds.size.y, renderer.bounds.size.x) * .8f;
            camera.transform.position = renderer.bounds.center + new Vector3(0, 0, -20);
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.clear;
            var output = new RenderTexture(608, 1080, 24, RenderTextureFormat.ARGB32); output.Create();
            var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false);
            var previous = RenderTexture.active;
            try
            {
                camera.targetTexture = output;
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = output });
                RenderTexture.active = output;
                pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                var visible = pixels.GetPixels32();
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-world-monster-" + entry.MonsterId + ".png"), pixels.EncodeToPNG());
                model.SetActive(false);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = output });
                pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                var hidden = pixels.GetPixels32();
                int rendered = visible.Where((color, index) => !color.Equals(hidden[index]) && color.a > 10).Count();
                Require(rendered > 1000, "The actual native world monster contributes visible rendered pixels: " + entry.MonsterId + " pixels=" + rendered);
                Debug.Log("CURRENT_NATIVE_WORLD_MONSTER_PIXELS id=" + entry.MonsterId + " pixels=" + rendered);
            }
            finally
            {
                camera.targetTexture = null; RenderTexture.active = previous;
                UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = qualityPipeline;
                output.Release(); Object.Destroy(output); Object.Destroy(pixels); Object.Destroy(camera.gameObject); Object.Destroy(light.gameObject);
            }
            Object.Destroy(model); Object.Destroy(parent);
            yield return null; yield return null; yield return null;
            Require(appearance.OpenTextureHandles == 0 && appearance.OpenAssetHandles == 0,
                "Destroying the actual native model returns every texture and asset lease");
            Require(failure == null, "Native model exit completes without a runtime failure: " + failure);
        }
    }
}
