using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Spine.Unity;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World.MapTracking;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeStageMonsterViews;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.EntityStageMonsterViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.MapMonsterLoading;
using Zjcs.Presentation.World;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class StageMonsterViewsValidation
{
    const string Active = "Zjcs.StageMonsterViewsValidation";
    static StageMonsterViewsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Original stage-monster view validation").AddComponent<Runner>();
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
    static object Get(object owner, string member) => NativeMap14SharedPrefabs.Get(owner, member);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    sealed class Lease : IDisposable { Action release; public Lease(Action release) { this.release = release; } public void Dispose() { var action = release; release = null; action?.Invoke(); } }
    // Tests the serialized native display with actual shared state. Full root
    // container registration and formal-map lifecycle are separate consumers.
    sealed class Scene : IServiceProvider, IECViewInjection, IEntityPoolScheduler
    {
        public NativeStageMonsterViewBindings Queries;
        public readonly List<Action> Timers = new List<Action>();
        public object GetService(Type type) => type.IsInstanceOfType(this) ? this : null;
        public void Inject(object target) { if (target is ECStageBehaviourBaseView stage) stage.StageQueries = Queries; }
        public IDisposable Subscribe(TimeSpan interval, Action action) { Timers.Add(action); return new Lease(() => Timers.Remove(action)); }
    }
    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0; Application.logMessageReceived += Observe;
            var steps = Check();
            while (true)
            {
                bool more;
                try { more = steps.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break; yield return steps.Current;
            }
            Application.logMessageReceived -= Observe;
            Debug.Log("CURRENT_STAGE_MONSTER_NATIVE_VIEW_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            using var world = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
            var load = world.LoadClient(_ => 1, 21); while (load.MoveNext()) yield return load.Current;
            var save = new OfflineMainlineSave(); save.Player.CharacterCreated = true; save.Player.CharacterName = "Isolated native monster";
            save.Player.Level = 1; save.Player.SubRank = 1; save.Player.InitialWeaponType = 201;
            save.Player.Wardrobe.Sex = 1; save.Player.Wardrobe.Profession = 1;
            save.Player.ProfessionLevels.Add(new OfflineProfessionLevel { Profession = 1, Level = 1 });
            var regions = ((IDictionary)Get(world.Data.Placement, "MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(region => region, _ => 0);
            save.World.Maps.Add(new OfflineMapProgress { MapClassId = 10, Regions = regions.Keys.Select(region => new OfflineRegionProgress { Region = region }).ToList() });
            var player = MainlineSharedPlayerProjection.Create(world, save, 731, _ => regions); world.StartClient(player, 23, 22);
            // Fresh shared snapshots must contain the original generated roster
            // before tracking or presentation modules inspect the entity.
            var originals = ((IDictionary)Get(world.Root.Container, "EntityDict")).Values.Cast<object>();
            var original = originals.Single(entity => world.GetPlacementId(Get(entity, "Id")) == 109);
            using var data = new NativeMap14SharedViewEntity(world.Assemblies, original);
            var queries = new NativeStageMonsterViewBindings(world); queries.Bind(data);
            var stageData = data.GetComponent<StageBehStageComponentData>();
            Require(stageData != null && ReferenceEquals(stageData, data.GetComponent<IStageBehStage>()), "One original stage component serves both shared input and display views");
            var nativeMonsters = stageData.GetMonsterList();
            var rosterType = stageData.Original.GetType().GetMethod("GetMonsterList").ReturnType;
            Debug.Log("CURRENT_STAGE_MONSTER_ROSTER type=" + nativeMonsters?.GetType().AssemblyQualifiedName + " count=" + (nativeMonsters as ICollection)?.Count);
            Require(nativeMonsters is IList list && list.Count > 0 && nativeMonsters.GetType() == rosterType && list[0].GetType() == rosterType.GetGenericArguments().Single(),
                "The actual original GameMonsterInfo records cross the binding unchanged");
            // The presentation metadata closure supplies MonsterInfo for the
            // original main-monster formula, after snapshot independence passed.
            var facts = new SharedMapTrackingFacts(world, Resources.Load<TextAsset>("MapTracking/data"), (a, b, c, d) => null);
            Require(queries.GetMainMonster(nativeMonsters) == 3206 && queries.GetMainMonster(null) == 0, "The original shared formula resolves the current first boar and its empty-input branch");
            var prefab = Resources.Load<GameObject>("World/NativeMonsters/5001"); Require(prefab, "The complete current original monster root is packaged");
            var staging = new GameObject("Inactive original root inspection"); staging.SetActive(false);
            var root = Object.Instantiate(prefab, staging.transform, false);
            var driver = root.GetComponentInChildren<ECViewDriver>(true); Require(driver, "The complete original ECViewDriver and native display exist");
            var scene = new Scene { Queries = queries };
            driver.ServiceProvider = scene; driver.ClientVisibilitySupporterFactory = new ConstantClientVisibilitySupporterFactory();
            var scopeRoot = new GameObject("Native stage display boundary");
            using var pools = new NativeMapMonsterPoolScope(scopeRoot.transform, scene, false);
            foreach (var loader in root.GetComponentsInChildren<MapMonsterLoader>(true)) loader.Configure(pools.Handler, NativeSpineMapMonsterFadeRenderer.Bind);
            // Activate the original display subtree, retaining its authored
            // hierarchy and component references, without starting other views.
            driver.transform.SetParent(scopeRoot.transform, false); driver.gameObject.SetActive(true);
            var stage = driver.GetView<ECStageBehStageView>(); Require(stage != null, "The original serialized stage view resolves to its shared implementation");
            Require(((IECView)stage).Order == 1 && stage.DelayTime == 0 && (int)stage.AwardDialogType == 2,
                "Authored stage order, delay and reward flags are retained");
            var animatorView = driver.GetView<Zjcs.Official.EntityTransformViews.ECAnimatorView>();
            Require(animatorView != null && ((IECView)animatorView).Order == 0, "The authored animator view precedes the monster stage view");
            ((IECView)animatorView).Load(data, false);
            ((IECView)stage).Load(data, false);
            Require(stage.GetMonsterId() == 3206 && stage.GetMonsterList().GetType() == nativeMonsters.GetType(), "The source view reads its owning original stage and monster list");
            int index = data.Stage.GetStateComponentIndex(Zjcs.Official.EntityWorldStages.StageComponentType.BehStage);
            Require(stage.GetCurrentStageId() == (index < 0 ? -1 : stageData.GetStageId(index)), "The source view uses the current original world-stage component index");
            var pipeline = GraphicsSettings.defaultRenderPipeline; var qualityPipeline = QualitySettings.renderPipeline;
            GraphicsSettings.defaultRenderPipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset"); QualitySettings.renderPipeline = null;
            var light = new GameObject("Neutral material fixture light").AddComponent<Light2D>(); light.lightType = Light2D.LightType.Global;
            light.color = Color.white; light.intensity = 1;
            var camera = new GameObject("Original native stage capture").AddComponent<Camera>(); camera.orthographic = true; camera.orthographicSize = 5;
            camera.transform.position = new Vector3(0, 0, -20); camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.clear;
            float deadline = Time.realtimeSinceStartup + 30;
            SkeletonMecanim skeleton = null;
            while (true)
            {
                pools.Tick(); skeleton = driver.GetComponentInChildren<SkeletonMecanim>();
                if (skeleton && skeleton.valid && skeleton.GetComponent<MeshFilter>().sharedMesh &&
                    skeleton.GetComponent<MeshRenderer>().sharedMaterials.All(material => material && material.mainTexture && !material.mainTexture.name.Contains("placeholder"))) break;
                Require(Time.realtimeSinceStartup < deadline && failure == null, "The source stage loads its native boar and textures: " + failure); yield return null;
            }
            for (int frame = 0; frame < 4; frame++) { pools.Tick(); yield return null; }
            var renderer = skeleton.GetComponent<MeshRenderer>(); camera.orthographicSize = Math.Max(renderer.bounds.size.y / 2, renderer.bounds.size.x / (2 * (608f / 1080))) * 1.15f;
            camera.transform.position = renderer.bounds.center + new Vector3(0, 0, -20);
            var output = new RenderTexture(608, 1080, 24, RenderTextureFormat.ARGB32); output.Create();
            var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false); var previous = RenderTexture.active; camera.targetTexture = output;
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = output }); RenderTexture.active = output;
            pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
            Require(pixels.GetPixels32().Count(color => color.a > 10 && Mathf.Max(color.r, color.g, color.b) - Mathf.Min(color.r, color.g, color.b) > 25) > 1000,
                "The serialized original stage view produces actual colored native-model pixels");
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-stage-monster-5001.png"), pixels.EncodeToPNG());
            camera.targetTexture = null; RenderTexture.active = previous; output.Release(); Object.Destroy(output); Object.Destroy(pixels);
            ((IECView)stage).Unload(); Require(!skeleton.gameObject.activeInHierarchy, "Original stage unload returns the native model through the shared pool");
            ((IECView)animatorView).Unload();
            pools.Dispose(); Object.Destroy(scopeRoot); Object.Destroy(staging); Object.Destroy(camera.gameObject); Object.Destroy(light.gameObject);
            yield return null; yield return null; yield return null;
            GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = qualityPipeline;
            Require(pools.OpenPrefabHandles == 0 && scene.Timers.Count == 0 && failure == null, "The native stage boundary exits without outstanding requests or subscriptions: " + failure);
        }
    }
}
