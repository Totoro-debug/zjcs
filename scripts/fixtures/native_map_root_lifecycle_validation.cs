using System;
using System.Reflection;
using Zjcs.Official.MapRootViews;
using Zjcs.Official.MapRootFog;
using Zjcs.Official.MapRootVisibility;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Offline.World.NativeMap14RootVisibility;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.EntityTipDotViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.LegacyWorldStages;
using Zjcs.Official.MapDisplays;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.Map13EntityVisibilityViews;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Offline.World.NativeMap14ClientEntities;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMap14VisibilityHandlers;
using Zjcs.Offline.World.NativeMapNpcPresentation;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;
using MapGroundType = Zjcs.Official.World.Map13Entities.GroundType;
using NativeIndex = Zjcs.Official.EntityIndex.MyEntityIndexHandler;
using NativeEntity = Zjcs.Official.EntityLifecycle.MyEntity;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class NativeMapRootLifecycleValidation
{
    const string Key = "Zjcs.NativeMapRootLifecycleValidation";
    static NativeMapRootLifecycleValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Native NPC lifecycle validation").AddComponent<NativeMapRootLifecycleRunner>();
        };
        EditorApplication.update += () => { if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", float.MaxValue)) Finish(new TimeoutException()); };
    }
    public static void Run()
    {
        SessionState.SetBool(Key, true); SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error == null) Debug.Log("NATIVE_MAP_ROOT_LIFECYCLE_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}
public sealed class NativeMapRootLifecycleRunner : MonoBehaviour
{
    Host host; Exception loggedError;
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    void OnEnable() => Application.logMessageReceived += OnLog;
    void OnDisable() => Application.logMessageReceived -= OnLog;
    void OnLog(string text, string stack, LogType type)
    { if (loggedError == null && (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)) loggedError = new InvalidOperationException(text + "\n" + stack); }
    void Update() => host?.UpdateFrames();
    void LateUpdate() => host?.LateFrames();
    IEnumerator Start()
    {
        var stack = new Stack<IEnumerator>(); stack.Push(Check());
        while (stack.Count > 0)
        {
            object next;
            try { if (!stack.Peek().MoveNext()) { stack.Pop(); continue; } next = stack.Peek().Current; }
            catch (Exception error) { NativeMapRootLifecycleValidation.Finish(error); yield break; }
            if (next is IEnumerator nested) { stack.Push(nested); continue; }
            yield return next;
        }
        NativeMapRootLifecycleValidation.Finish(loggedError);
    }
    IEnumerator Check()
    {
        Application.runInBackground = true; AudioListener.volume = 0;
        MapPlayerTipNodeValidation.Verify();
        var graphNodes = AssetDatabase.FindAssets("t:TipDotGraphNode", new[] { "Assets/Official/World/Map/10/NativeRootCurrent" })
            .Select(id => AssetDatabase.LoadAssetAtPath<TipDotGraphNode>(AssetDatabase.GUIDToAssetPath(id))).ToArray();
        Require(graphNodes.Length > 0 && graphNodes.All(node => node && node.graph && node.TipDotNode != null),
            "Every original MapPlayer graph node and concrete managed condition survives native import");
        Require(graphNodes.Select(node => node.TipDotNode.GetType().Name).Where(name => name != "TipDotCommonNode").Distinct().Count() == 5,
            "All five original equipment, skill and HP condition node types are retained");
        using var world = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
        var load = world.LoadClient(_ => 1, 21); while (load.MoveNext()) yield return load.Current;
        var save = new OfflineMainlineSave(); save.Player.CharacterCreated = true; save.Player.CharacterName = "Isolated native NPC";
        save.Player.Level = 1; save.Player.SubRank = 1; save.Player.InitialWeaponType = 201;
        save.Player.Wardrobe.Sex = 1; save.Player.Wardrobe.Profession = 1;
        save.Player.ProfessionLevels.Add(new OfflineProfessionLevel { Profession = 1, Level = 1 });
        var raw = ((IDictionary)NativeMap14SharedPrefabs.Get(world.Data.Placement, "MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(r => r, _ => 0);
        save.World.Maps.Add(new OfflineMapProgress { MapClassId = 10, Regions = raw.Keys.Select(r => new OfflineRegionProgress { Region = r }).ToList() });
        var player = MainlineSharedPlayerProjection.Create(world, save, 731, _ => raw);
        // Explicit isolated snapshot, passed through the same original codec
        // and platform restore boundary as a committed local map save.
        var size = new Zjcs.Offline.World.NativeMap14RootFog.NativeMap14RootFogInputs(world.Assemblies,world.Root.Root).Ground.Info.Size;
        var visibilityData = Activator.CreateInstance(world.Assemblies.CommonType("MapGroundGridBoolData"),size.Y,size.X);
        visibilityData.GetType().GetMethod("SetPosValue").Invoke(visibilityData,new object[]{23,22,true});
        var snapshot = (byte[])world.Assemblies.CommonType("GridVisibilityCompressUtils").GetMethod("DoMyZip").Invoke(null,new[]{visibilityData});
        Zjcs.Offline.World.NativeMapRootPresentation.NativeMapRootVisibilitySnapshot.Restore(world,snapshot);
        world.StartClient(player, 23, 22);
        var catalog = AssetDatabase.LoadAssetAtPath<NativeSpineAppearanceCatalog>("Assets/Official/World/Map/10/NativeNpcViewsCurrent/IslandNpcAppearanceCatalog.asset");
        var appearanceConfig = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
        using var appearanceManager = new AppearanceAssetManager(appearanceConfig, _ => new Lease());
        using var appearance = new NativeSpineAppearanceBindings(catalog, appearanceManager);
        var previousSceneFactory = Zjcs.Official.StoryPlayableManager.StoryPlayableInstantiation.Resolve;
        host = new Host(world, player, gameObject, appearance);
        using var state = new NativeMap14ClientEntityState(world.Assemblies, world.Root, world.Data, world.Configuration, 731,
            () => false, bindComponents: host.BindState);
        host.SetState(state);
        var loader = new MyEntityLoadHandler(host, host, true); host.Loader = loader;
        // This fixture selects the real root and exclusive NPC presentations.
        // Remaining shared entity/player presentations and formal story entry are outside this fixture.
        var initialize = host.MyContainer.Init(state, new Bootstrap(host)); while (initialize.MoveNext()) yield return initialize.Current;
        yield return CheckRoot(world);
        NativeEntity first = null;
        host.MyContainer.MyClientStoryNPCEntityHandler.CreateClientEntity(8402, new Pos2d(23, 23), entity => first = entity);
        float start = Time.time; while (!first && Time.time - start < 10) yield return null;
        Require(first && first.myStarted && first.Id.ContainerId == -1 && first.Id.EntityId == -1, "Original exclusive NPC creation/start/identity");
        var driver = first.GetComponentInChildren<ECViewDriver>(true); Require(driver, "Original MyMapDisplay acquired the actual native view");
        Require(first.Components.Count >= 10 && driver.GetView<ECWorldStageView>() != null, "Complete native root and ordered managed views");
        Require(driver.GetView<ECClientVisibilityView>().IsVisible, "Original NPC client visibility is active");
        Require(first.GetComponent<Zjcs.Official.EntityWorldInput.MyEntityPlayerInteraction>().Component != null, "Actual player interaction projection");
        Require(first.GetComponent<MyWorldNpc>().Component != null, "Actual original NPC marker state");
        var native = (NativeMap14SharedViewEntity)first.Entity;
        Require(native.Grid.Pos == new Pos2d(23, 23) && first.transform.localPosition.x != -10000, "Original grid binding and position restoration");
        Require(host.Assets.OpenHandles >= 2, "Original root provider and view pool own independent leases");
        yield return null;
        var movement = first.GetComponent<Zjcs.Official.EntityClientComponents.MoveAgent>();
        Require(movement && !movement.IsMoving, "Source NPC movement handler was injected before Awake");
        movement.Move(new List<Pos2d> { new Pos2d(23, 23), new Pos2d(24, 23) }, 2f);
        start = Time.time; while (movement.IsMoving && Time.time - start < 4) yield return null;
        var destination = native.Grid.GridToPosition(new Pos2d(24, 23));
        Require(!movement.IsMoving && Vector2.Distance(first.transform.localPosition, destination) < .001f, "Original NPC movement advances using the actual shared clock and grid geometry");
        state.Grid(first.Entity).Pos = new Pos2d(24, 23);
        yield return Capture(first);
        bool removed = false; host.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(8402, () => removed = true);
        start = Time.time; while (!removed && Time.time - start < 5) yield return null;
        Require(removed && host.MyContainer.MyClientStoryNPCEntityHandler.ClientEntities.Count == 0, "Original NPC end/remove/callback");
        NativeEntity second = null;
        host.MyContainer.MyClientStoryNPCEntityHandler.CreateClientEntity(8402, new Pos2d(24, 23), entity => second = entity);
        start = Time.time; while (!second && Time.time - start < 5) yield return null;
        Require(second && second.Id.EntityId == -2 && second.GetComponentInChildren<ECViewDriver>(true) == driver,
            "Original display pool reuses the same view for the next original client identity");
        removed = false; host.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(8402, () => removed = true);
        start = Time.time; while (!removed && Time.time - start < 5) yield return null;
        Require(removed, "Second native NPC removal");
        var resources = host.Assets; var inputSamples = host.Input; host.Dispose(); host = null; loader.Dispose(); yield return null; yield return null;
        Require(inputSamples.Count == 0, "Original root input unsubscribes at destruction");
        Require(resources.OpenHandles == 0 && ReferenceEquals(Zjcs.Official.StoryPlayableManager.StoryPlayableInstantiation.Resolve, previousSceneFactory),
            "Original root/display leases and the owning scene's instance-factory binding are released");
        Require(appearance.OpenAssetHandles == 0 && appearance.OpenTextureHandles == 0, "Native display disposal releases original appearance resources");
        Object.Destroy(appearanceConfig);
        Debug.Log("Verified original exclusive NPC creation with actual shared Map10 data, full native island root and NPC view loading, root input and fog, event lifecycle, display-pool reuse and resource cleanup. Remaining shared entity/player presentations and formal graph entry require integration.");
    }
    IEnumerator CheckRoot(MainlineSharedWorld world)
    {
        var entity = host.MyContainer.MyRootEntity;
        Require(entity && entity.ClassId == 10 && entity.myStarted, "Exact original map-root loaded and started");
        var driver = entity.GetComponentInChildren<ECViewDriver>(true);
        Require(driver && driver.GetView<ECMapView>() != null && driver.GetView<ECMapCharacterSpawnerView>() != null,
            "Original root retains its complete managed view list");
        var mapView = driver.GetView<ECMapView>();
        var fogView = driver.GetView<ECGridVisibilityAgentView>();
        Require(fogView != null && ReferenceEquals(fogView.GridVisibility.Original,
            entity.Entity.GetComponent<FogVisibilityAgentData>().Original), "Actual original root visibility state identity");
        var input = entity.GetComponentInChildren<MapInput>(true);
        Require(input && input.enabled && host.Input.Count == 1, "Original native map input subscribed before Awake");
        host.Input.Click(input.gameObject, new Vector2(3, 4));
        Require(host.MapClicks == 1 && host.LastClick == new Vector2(3, 4), "Original map input forwards process-local physical clicks");
        using (var hook = mapView.SubscribeHookMapInput(new EcEntityIdentifier(20, 777)))
        {
            Require(hook != null && !input.enabled && mapView.SubscribeHookMapInput(new EcEntityIdentifier(20, 777)) == null,
                "Original input hook disables map clicks and rejects duplicate identifiers");
            host.Input.Click(input.gameObject, Vector2.zero); Require(host.MapClicks == 1, "Hooked original map input ignores clicks");
        }
        Require(input.enabled && mapView.SubscribeHookMapInput(default) == null, "Original hook release restores input; invalid identifiers are ignored");
        var unrelated = new GameObject("Unrelated isolated click target"); host.Input.Click(unrelated, Vector2.zero);
        Require(host.MapClicks == 1, "Original map input rejects unrelated targets"); Object.Destroy(unrelated);
        var ground = fogView.GridVisibility.GetComponent<FogGroundData>();
        var fog = fogView.CloudController; Require(fog && ground.Info.Size.X > 0, "Complete original cloud component and ground geometry");
        host.Materials.CaptureInitialized(fog);
        Require(!AssetDatabase.Contains(fog.CloudMat) && !AssetDatabase.Contains(fog.Cloud.sharedMaterial), "Original cloud writes only to materials owned by this map");
        var concealed = new List<Pos2d>();
        for (int x = 0; x < ground.Info.Size.X && concealed.Count < 3; x++)
            for (int y = 0; y < ground.Info.Size.Y && concealed.Count < 3; y++)
                if (!fogView.GridVisibility.GetPosVisibility(x,y)) concealed.Add(new Pos2d(x,y));
        Require(concealed.Count == 3, "Actual current island contains concealed cells");
        fogView.SetUnlockCellSrcPosOverridePos(new Pos2d(23,22));
        Require(entity.GetComponent<Zjcs.Official.MapRootViews.MyGridVisibilityAgent>(), "Current official legacy field component is retained");
        var original = fogView.GridVisibility.Original;
        int updates = 0; fogView.OnPosVisibilityUpdate += (p, before, after) => { Require(!before && after, "Original cell visibility transition"); updates++; };
        void Unlock(Pos2d pos, bool animated)
        {
            var native = Activator.CreateInstance(world.Assemblies.CommonType("Pos2d"), pos.X, pos.Y);
            Require((bool)original.GetType().GetMethod("UnlockOneCell").Invoke(original, new[] { native, (object)animated }), "Original cell unlock accepted");
        }
        Unlock(concealed[0], false); Require(!fog.Contains(concealed[0]) && updates == 1, "Original immediate unlock removes cloud");
        fogView.BanCloudControllerReveal(true);
        Unlock(concealed[1], true);
        Require(fog.Contains(concealed[1]) && ((ICollection)Field(fogView, "mBanCloudPosList")).Count == 1,
            "Original reveal ban queues the native visibility event");
        fogView.BanCloudControllerReveal(false);
        Require(((ICollection)Field(fogView,"mBanCloudPosList")).Count == 0 && ((IDictionary)Field(fog,"mFadingClouds")).Contains(concealed[1]),
            "Original reveal queue resumes from authored source position");
        yield return null; yield return null;
        Require(fog.Cloud.GetComponent<MeshFilter>().sharedMesh.vertexCount > 0, "Original cloud controller builds its actual visible mesh");
        var texture = new RenderTexture(384, 640, 24); texture.Create(); host.MapCamera.targetTexture = texture; host.MapCamera.Render();
        var previous = RenderTexture.active; RenderTexture.active = texture;
        var image = new Texture2D(384,640,TextureFormat.RGB24,false); image.ReadPixels(new Rect(0,0,384,640),0,0); image.Apply(); RenderTexture.active = previous;
        Require(image.GetPixels32().Any(p => p.r > 20 && p.g > 20 && p.b > 20), "Actual original root cloud renders pixels");
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-map-root-cloud.png"), image.EncodeToPNG());
        Object.Destroy(image); host.MapCamera.targetTexture = null; texture.Release(); Object.Destroy(texture);
    }
    static object Field(object owner, string name) => owner.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance).GetValue(owner);
    IEnumerator Capture(NativeEntity actor)
    {
        var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        Require(pipeline, "Actual shared original render pipeline"); GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("Isolated native NPC light").AddComponent<Light2D>(); light.lightType = Light2D.LightType.Global; light.intensity = 1;
        var renderer = actor.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true); Require(renderer && renderer.valid, "Complete actual NPC view model initialized");
        yield return null;
        var bounds = renderer.GetComponent<MeshRenderer>().bounds;
        var camera = new GameObject("Native NPC lifecycle camera").AddComponent<Camera>(); camera.orthographic = true;
        camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, bounds.center.z - 10);
        camera.orthographicSize = Mathf.Max(bounds.size.x, bounds.size.y) * .7f; camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.black;
        var texture = new RenderTexture(384, 384, 24); texture.Create(); camera.targetTexture = texture; camera.Render();
        var previous = RenderTexture.active; RenderTexture.active = texture;
        var image = new Texture2D(384, 384, TextureFormat.RGB24, false); image.ReadPixels(new Rect(0, 0, 384, 384), 0, 0); image.Apply(); RenderTexture.active = previous;
        Require(image.GetPixels32().Count(p => p.r > 10 || p.g > 10 || p.b > 10) > 500, "Actual complete native NPC view renders visible source pixels");
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-map-root-npc-lifecycle.png"), image.EncodeToPNG());
        Object.Destroy(image); camera.targetTexture = null; texture.Release(); Object.Destroy(texture); Object.Destroy(camera.gameObject); Object.Destroy(light.gameObject);
    }
    sealed class Host : IServiceProvider, IECViewInjection, IECViewFrameSource, IECViewMapRootLifetime,
        IEntityLoadContainer, IMyContainerHandler, IMapMovementContainer, IEcEntityBufferEventHandleModule,
        ILegacyWorldStageEntityLookup, IApplicationService, IEntityPoolScheduler, IMapDisplayInstantiation,
        IProfessionTipDotSystem, IProfessionTipDotSystemController, IEntityTipDotQueries, IMapRootViewContext, IRootFogPlatform, IMapRootInputSupport, IDisposable
    {
        readonly MainlineSharedWorld world; readonly object player; readonly GameObject root, staging;
        readonly NativeMapNpcInstantiation instances; readonly NativeIndex index;
        readonly NativeMapNpcInstantiationScope instanceScope;
        readonly NativeMapNpcMapQueries map; readonly MapDisplayManager displays;
        readonly NativeMap14VisibilityHandlerScope visibility;
        readonly MainlineStoryPlayableScope playables; readonly IEntityTipDotQueries previousTip;
        NativeMap14ClientEntityState state; Action<ECViewFrameUnit> updates, lates;
        public NativeMapNpcStateBindings States { get; }
        public NativeMapNpcResources Assets { get; }
        readonly NativeMap14RootVisibilityBindings rootStates;
        readonly NativeMap14FogPlayerInputs fogPlayer;
        public readonly InputSamples Input = new InputSamples();
        public readonly Zjcs.Offline.World.NativeMapRootPresentation.NativeMapRootMaterialScope Materials = new Zjcs.Offline.World.NativeMapRootPresentation.NativeMapRootMaterialScope();
        public Camera MapCamera { get; }
        public bool IsMapScene => true;
        public int MapClicks { get; private set; }
        public Vector2 LastClick { get; private set; }
        public void ClickPos(Vector2 p, bool isLogicClick) { Require(!isLogicClick, "Native physical click branch"); MapClicks++; LastClick = p; }
        public object GetMapCharacterView(NativeEntity entity)
        {
            Require(entity.ClassId == 10 || entity.ClassId == 8402, "Fixture does not present shared player/other entities"); return null;
        }
        public void BindState(NativeMap14SharedViewEntity entity) { States.Bind(entity); rootStates.Bind(entity); }
        public MyEntityLoadHandler Loader;
        public ClientContainer MyContainer { get; }
        public IMapMovementGround GridGround { get; }
        public bool Destroying { get; private set; }
        public Host(MainlineSharedWorld world, object player, GameObject parent, NativeSpineAppearanceBindings appearance)
        {
            this.world = world; this.player = player;
            root = new GameObject("Original NPC container boundary"); root.transform.SetParent(parent.transform, false); root.SetActive(false);
            staging = new GameObject("Inactive native NPC staging"); staging.transform.SetParent(parent.transform, false); staging.SetActive(false);
            MyContainer = root.AddComponent<ClientContainer>(); MyContainer.myEntitySlot = root.transform; MyContainer.MyContainerHandler = this;
            Assets = new NativeMapNpcResources("Map10/Native/Root/registry"); States = new NativeMapNpcStateBindings(world, player);
            rootStates = new NativeMap14RootVisibilityBindings(world.Assemblies);
            fogPlayer = new NativeMap14FogPlayerInputs(world.Assemblies,
                () => world.ClientCharacter.GetType().GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(world.ClientCharacter, new[] { world.Assemblies.CommonType("CharacterComponent") }),
                id => MyContainer.GetEntity(id), _ => throw new NotSupportedException("Fixture contains no transfer presentation"), () => null);
            var cam = new GameObject("Native root fog camera"); cam.transform.SetParent(root.transform, false);
            MapCamera = cam.AddComponent<Camera>(); MapCamera.orthographic = true; MapCamera.orthographicSize = 6; MapCamera.aspect = 540f/960;
            var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
            GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
            map = new NativeMapNpcMapQueries(world, root.transform, Assets, () => Destroying, () => false);
            index = new NativeIndex { Context = Assets }; index.Initialize();
            GridGround = new SharedMapMovementGround(world.Assemblies, world.Root.Ground);
            MapCamera.transform.position = new Zjcs.Offline.World.NativeMap14RootFog.NativeMap14RootFogInputs(world.Assemblies, world.Root.Root).Ground.GridToPos(23,22) + new Vector3(0,0,-10);
            playables = MainlineStoryPlayableScope.AttachTo(parent); visibility = new NativeMap14VisibilityHandlerScope(MyContainer);
            instances = new NativeMapNpcInstantiation(staging.transform, this, new MapClientVisibilitySupporterFactory { MapRootManagerProxy = this }, appearance, InjectMono);
            instanceScope = new NativeMapNpcInstantiationScope(root.transform, instances);
            displays = new MapDisplayManager { MapRootManagerProxy = map, ResourceLoader = Assets, ServiceProvider = this, Queries = map, LowMemory = new Zjcs.Official.StoryPlayables.GAction() };
            displays.Initialize(); previousTip = EntityTipDotServices.Queries; EntityTipDotServices.Queries = this; root.SetActive(true);
        }
        public void SetState(NativeMap14ClientEntityState value) { state = value; MyContainer.SharedServices = state; }
        public object GetService(Type type) => type == typeof(IEntityLoadFacts) ? state : type == typeof(IResourceLoader) ? Assets
            : type == typeof(IMyEntityIndexHandler) ? index : type == typeof(IEntityLoadInstantiation) ? instances
            : type == typeof(Zjcs.Official.EntityStoryOperations.IEntityMapConditionContext) ? States.StoryContext
            : type.IsInstanceOfType(this) ? this : throw new NotSupportedException("Native NPC test host boundary: " + type.FullName);
        void InjectMono(MonoBehaviour component)
        {
            if (component is CloudController2 fog) { Materials.Bind(fog); fog.Platform = this; }
            if (component is MapInput mapInput) { mapInput.MapInputProxy = this; mapInput.InputOperationModule = Input; }
            if (component is Zjcs.Official.EntityClientComponents.MoveAgent movement) movement.Runtime = States.MovementRuntime;
            if (component is MyMapDisplay display) { display.MapRootManagerProxy = map; display.MapDisplayManager = displays; display.MyMapPositionHandler = map; display.Queries = map; }
            if (component is MyWorldStage stage) { stage.MapRootManagerProxy = this; stage.MyPlayableManager = playables.Manager; stage.EcEntityBufferEventHandleModule = this; }
            if (component is MapEntityTipDotNodeLinker linker) { linker.Controller = this; linker.TipDotSystem = this; }
            if (component is Zjcs.Official.WorldUI.WorldMultiLanguageText text) { text.Localizer = key => key; text.FontProvider = () => Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic"); }
        }
        public void Inject(object value)
        {
            if (value is ECMapView mapView) mapView.MapRootManagerProxy = this;
            if (value is ECGridVisibilityAgentView gridView) { gridView.MapRootManagerProxy = this; gridView.Player = fogPlayer; }
            if (value is ECWorldStageView stage) stage.EcEntityBufferEventHandleModule = this;
            if (value is ECPlayableSupporterView playable) { playable.MyPlayableManager = playables.Manager; playable.ServiceProvider = this; }
            if (value is ECSpineShallowEffectStaticView shallow) shallow.MyContainerHandler = this;
            if (value is ECClientVisibilityView client) client.EntityClientVisibilityHandlerFactory = visibility.Factory;
        }
        public GameObject Instantiate(GameObject prefab) => instances.Instantiate(prefab);
        public IDisposable Subscribe<T>(ECViewEntityData entity, Action<T> callback) where T : IEcEntityBufferEventContext =>
            ((NativeMap14SharedViewEntity)entity).Stage.Subscribe((Action<EntityWorldStageUpdateEventMessage>)(object)callback);
        public IDisposable SubscribeUpdate(Action<ECViewFrameUnit> callback) { updates += callback; return new Lease(() => updates -= callback); }
        public IDisposable SubscribePreLateUpdate(Action<ECViewFrameUnit> callback) { lates += callback; return new Lease(() => lates -= callback); }
        public void UpdateFrames() => updates?.Invoke(default); public void LateFrames() => lates?.Invoke(default);
        MonoBehaviour IEntityLoadContainer.Host => MyContainer;
        public Zjcs.Official.EntityLifecycle.MyContainer LifecycleContainer => MyContainer;
        public IEntityLoadSharedContainer Container => state;
        public Transform EntitySlot => MyContainer.myEntitySlot;
        public bool ExistEntityGroupByClassId(int id) => MyContainer.ExistEntityGroupByClassId(id);
        ECViewEntityBinding ILegacyWorldStageEntityLookup.GetEntity(EcEntityIdentifier id) => MyContainer.GetEntity(id)?.GetComponent<Zjcs.Offline.World.NativeMap14EntityLifecycle.NativeMyEntityBinding>();
        NativeEntity IMyContainerHandler.MyRootEntity => MyContainer.MyRootEntity;
        IClientEntityContainer IMyContainerHandler.Container => state;
        EntityGridGroundData IMyContainerHandler.GridGround => state.RootEntity.GetComponent<EntityGridGroundData>();
        ECViewEntityData IMyContainerHandler.RootEntity => state.RootEntity;
        public void RegisterContainer(ClientContainer container, IClientEntityContainer source) { Require(container == MyContainer && source == state, "Actual original container registration"); }
        public void UnregisterContainer() { }
        public IDisposable SubscribeLowMemory(Action callback) => new Lease();
        public IDisposable Subscribe(TimeSpan interval, Action callback) => new Lease();
        public bool IsShowTipDot => true; public bool TempLimitShowTip => false;
        public Action OnTipDotShowChanged { get; set; }
        public SafeAction OnTipDotSystemInited { get; set; } public SafeAction OnTipDotSystemPreClear { get; set; }
        public TipDotGraphType? GetGraphType(string graph) => null;
        public bool LinkNodeStateChange(TipDotNodeKey key, GameObject owner, Action<TipDotStateInfo> callback) => throw new InvalidOperationException("Exclusive NPC must not be added to the original shared map entity dictionary.");
        public bool UnlinkNodeStateChange(TipDotNodeKey key, GameObject owner, Action<TipDotStateInfo> callback) => false;
        public bool IsLeader => (bool)world.Assemblies.Shared.GetType("MeManager", true).GetProperty("IsLeader").GetValue(world.Assemblies.Shared.GetType("MeManager", true).GetProperty("Instance").GetValue(null));
        public long MainPlayerId => 731;
        ECViewEntityData IEntityTipDotQueries.GetEntity(EcEntityIdentifier id)
        {
            var original = world.Root.Container.GetType().GetMethod("GetEntity", new[] { world.Assemblies.CommonType("EcEntityIdentifier") }).Invoke(world.Root.Container,
                new[] { Activator.CreateInstance(world.Assemblies.CommonType("EcEntityIdentifier"), id.ContainerId, id.EntityId) });
            return original == null ? null : state.Wrap(original);
        }
        public int GetContainerClassId(ECViewEntityData entity) => world.Data.MapClassId;
        public Pos2d GetPosition(ECViewEntityData entity) => ((NativeMap14SharedViewEntity)entity).Grid.Pos;
        public string GetEntityTag(ECViewEntityData entity) => States.StoryContext.GetEntityTag(entity);
        public EntityTipDotExtendInfo GetExtendInfo(int classId) => throw new NotSupportedException();
        public EntityTipDotMapInfo GetMapInfo(int id) => new EntityTipDotMapInfo { MapGroupId = map.GetMapGroupId(id) };
        public string GetReddotGraphName(ECViewEntityData entity, int group, int mapId, string tag) => throw new NotSupportedException();
        public void Dispose()
        {
            Destroying = true; MyContainer.RemoveAllEntities(); displays.Dispose(); index.Dispose(); instanceScope.Dispose(); Materials.Dispose(); EntityTipDotServices.Queries = previousTip;
            Object.Destroy(root); Object.Destroy(staging);
        }
    }
    sealed class Bootstrap : IEntityLoadHandler
    {
        readonly Host host; public Bootstrap(Host host) { this.host = host; }
        public IEnumerator LoadForInit(Action<NativeEntity> callback)
        {
            bool complete = false;
            host.Loader.CreateMyEntity(host.Container.RootEntity, false, entity => { callback(entity); complete = true; });
            float deadline = Time.time + 10;
            while (!complete && Time.time < deadline) yield return null;
            Require(complete, "Original root entity loader completed");
        }
        public void CreateMyEntity(ECViewEntityData entity, bool fresh, Action<NativeEntity> callback) => host.Loader.CreateMyEntity(entity, fresh, callback);
        public void PreLoadGameObject(int id, Action<NativeEntity> callback = null) => host.Loader.PreLoadGameObject(id, callback);
        public void OnBeforeRemoveAllEntities() => host.Loader.OnBeforeRemoveAllEntities();
        public void DestroyMyEntity(NativeEntity entity)
        {
            host.Loader.DestroyMyEntity(entity);
        }
        public void Dispose() { }
    }
    sealed class InputSamples : IInputOperationModule
    {
        Action<OnGameObjectClickResult> clicks;
        public int Count => clicks?.GetInvocationList().Length ?? 0;
        public bool Enable { get; set; } = true;
        public void Click(GameObject target, Vector2 position) { if (Enable) clicks?.Invoke(new GameObjectInputResult(target,position)); }
        public void HookOnInput<T>(Action<T> callback) where T:IInputOperationResult
        { Require(typeof(T) == typeof(OnGameObjectClickResult), "Fixture map click channel"); clicks += (Action<OnGameObjectClickResult>)(object)callback; }
        public void UnhookOnInput<T>(Action<T> callback) where T:IInputOperationResult => clicks -= (Action<OnGameObjectClickResult>)(object)callback;
        public long Block<T>() where T:IInputOperationResult => throw new NotSupportedException();
        public long Block(InputOperationLayer layer) => throw new NotSupportedException();
        public void Unblock(long signature) => throw new NotSupportedException();
    }
    sealed class Lease : IDisposable { Action release; public Lease(Action release = null) { this.release = release; } public void Dispose() { var callback = release; release = null; callback?.Invoke(); } }
}
