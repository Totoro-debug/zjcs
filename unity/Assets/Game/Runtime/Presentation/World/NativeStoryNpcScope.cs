using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;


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
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Offline.World.NativeMap14ClientEntities;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMap14VisibilityHandlers;
using Zjcs.Offline.World.NativeMapNpcPresentation;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;
using NativeIndex = Zjcs.Official.EntityIndex.MyEntityIndexHandler;
using NativeEntity = Zjcs.Official.EntityLifecycle.MyEntity;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.World
{
    public sealed class NativeStoryNpcScope : IServiceProvider, IECViewInjection, IECViewFrameSource, IECViewMapRootLifetime,
        IEntityLoadContainer, IMyContainerHandler, IMapMovementContainer, IEcEntityBufferEventHandleModule,
        ILegacyWorldStageEntityLookup, IApplicationService, IEntityPoolScheduler, IMapDisplayInstantiation,
        IProfessionTipDotSystem, IProfessionTipDotSystemController, IEntityTipDotQueries, INativeMap14ClientMovement, Zjcs.Official.StoryNpcRequests.IStoryNpcMapRoot, IDisposable
    {
        readonly MainlineSharedWorld world;
        readonly object player, functionDisablePolicy;
        readonly IDisposable displayLowMemorySubscription; readonly GameObject root, staging;
        readonly NativeMapNpcInstantiation instances; readonly NativeIndex index;
        readonly NativeMapNpcInstantiationScope instanceScope;
        readonly NativeMapNpcMapQueries map; readonly MapDisplayManager displays;
        readonly NativeMap14VisibilityHandlerScope visibility;
        readonly FocusContext focusContext;
        readonly MainlineStoryPlayableScope playables; readonly IEntityTipDotQueries previousTip;
        NativeMap14ClientEntityState state; Action<ECViewFrameUnit> updates, lates;
        public NativeMapNpcStateBindings States { get; }
        public NativeMapNpcResources Assets { get; }
        public MyEntityLoadHandler Loader;
        public ClientContainer MyContainer { get; }
        public IMapMovementGround GridGround { get; }
        public bool Destroying { get; private set; }
        public NativeStoryNpcScope(MainlineSharedWorld world, object player, GameObject parent, NativeSpineAppearanceBindings appearance, MainlineStoryPlayableScope playableScope, Func<Vector3> playerPosition,
            Func<GameObject, NativeSpineAppearanceBindings> appearanceForPrefab = null)
        {
            this.world = world; this.player = player;
            var policyType = world.Assemblies.CommonType("MapEntityFunctionDisableInfoParser");
            // This original method reads ServerInfoManager directly and does
            // not consume the parser's entity-specific configuration table.
            functionDisablePolicy = world.Configuration.Manager.GetParser(policyType) ?? Activator.CreateInstance(policyType);
            focusContext = new FocusContext(playerPosition);
            root = new GameObject("Original story NPC container"); root.transform.SetParent(parent.transform, false); root.SetActive(false);
            staging = new GameObject("Inactive native NPC staging"); staging.transform.SetParent(parent.transform, false); staging.SetActive(false);
            MyContainer = root.AddComponent<ClientContainer>(); MyContainer.myEntitySlot = root.transform; MyContainer.MyContainerHandler = this;
            Assets = new NativeMapNpcResources("Map10/NativeStoryPlayables/story-registry"); States = new NativeMapNpcStateBindings(world, player);
            map = new NativeMapNpcMapQueries(world, root.transform, Assets, () => Destroying, IsMapForbidLowMemoryDeal);
            index = new NativeIndex { Context = Assets }; index.Initialize();
            GridGround = new SharedMapMovementGround(world.Assemblies, world.Root.Ground);
            playables = playableScope; visibility = new NativeMap14VisibilityHandlerScope(MyContainer);
            instances = new NativeMapNpcInstantiation(staging.transform, this, new MapClientVisibilitySupporterFactory { MapRootManagerProxy = this }, appearance, InjectMono, appearanceForPrefab);
            instanceScope = new NativeMapNpcInstantiationScope(root.transform, instances);
            displays = new MapDisplayManager { MapRootManagerProxy = map, ResourceLoader = Assets, ServiceProvider = this, Queries = map, LowMemory = new Zjcs.Official.StoryPlayables.GAction() };
            displays.Initialize(); displayLowMemorySubscription = SubscribeLowMemory(() => displays.LowMemory.Invoke()); previousTip = EntityTipDotServices.Queries; EntityTipDotServices.Queries = this; root.AddComponent<NativeStoryNpcFrames>().Scope = this; root.SetActive(true);
        }
        public IEnumerator Initialize()
        {
            state = new NativeMap14ClientEntityState(world.Assemblies, world.Root, world.Data, world.Configuration,
                MainPlayerId, IsMapForbidLowMemoryDeal, this, States.Bind, entity => entity.Id == state.RootEntity.Id);
            SetState(state);
            Loader = new MyEntityLoadHandler(this, this, true);
            var initialize = MyContainer.Init(state, new Bootstrap(this));
            while (initialize.MoveNext()) yield return initialize.Current;
        }
        public IEnumerator Create(int classId, Pos2d position, bool movable, Action<NativeEntity> callback, bool exclusive = true)
        {
            NativeEntity actor = null;
            bool completed = false;
            Action<NativeEntity> created = entity => { actor = entity; completed = true; };
            if (exclusive) MyContainer.MyClientStoryNPCEntityHandler.CreateClientEntity(classId, position, created, movable);
            else MyContainer.MyClientEntityHandler.CreateClientEntity(classId, position, created, movable);
            while (!completed && !Destroying) yield return null;
            if (Destroying) yield break;
            if (!actor) throw new InvalidOperationException("Original story NPC creation failed: " + classId);
            callback(actor);
        }
        public IEnumerator Remove(int classId)
        {
            bool done = false;
            MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(classId, () => done = true);
            while (!done && !Destroying) yield return null;
        }
        public void ClearActors()
        {
            MyContainer.MyClientEntityHandler.RemoveAllClientEntities();
            MyContainer.MyClientStoryNPCEntityHandler.RemoveAllClientEntities();
        }
        public bool Owns(GameObject actor) => actor && actor.transform.IsChildOf(root.transform);
        public bool HasMoveAgent(NativeEntity actor) => actor.GetComponent<Zjcs.Official.EntityClientComponents.MoveAgent>();
        public void AddMoveAgent(NativeEntity actor)
        {
            // All supported source roots already carry their original MoveAgent.
            // Adding an active component before runtime injection would run Awake too early.
            throw new InvalidOperationException("Supported original story root is missing MoveAgent: " + actor.Entity.ClassId);
        }
        sealed class FocusContext : IEntityFocusPlayerContext
        {
            readonly Func<Vector3> player; public FocusContext(Func<Vector3> player) { this.player = player; }
            public Vector3 MyCharacterWorldPosition => player();
        }
        public void SetState(NativeMap14ClientEntityState value) { state = value; MyContainer.SharedServices = state; }
        public object GetService(Type type) => type == typeof(IEntityLoadFacts) ? state : type == typeof(IResourceLoader) ? Assets
            : type == typeof(IMyEntityIndexHandler) ? index : type == typeof(IEntityLoadInstantiation) ? instances
            : type == typeof(Zjcs.Official.EntityStoryOperations.IEntityMapConditionContext) ? States.StoryContext
            : type.IsInstanceOfType(this) ? this : throw new NotSupportedException("Unbound native story NPC service: " + type.FullName);
        void InjectMono(MonoBehaviour component)
        {
            if (component is Zjcs.Official.StorySounds.MyPlayableSound sound) OfficialMainlineMapRuntime.BindNativeIslandPlayableSound(sound);
            if (component is Zjcs.Official.EntityClientComponents.MoveAgent movement) movement.Runtime = States.MovementRuntime;
            if (component is MyMapDisplay display) { display.MapRootManagerProxy = map; display.MapDisplayManager = displays; display.MyMapPositionHandler = map; display.Queries = map; }
            if (component is MyWorldStage stage) { stage.MapRootManagerProxy = this; stage.MyPlayableManager = playables.Manager; stage.EcEntityBufferEventHandleModule = this; }
            if (component is SpineShallowEffectStatic shallow) shallow.MyContainerHandler = this;
            if (component is MapEntityTipDotNodeLinker linker) { linker.Controller = this; linker.TipDotSystem = this; }
            if (component is Zjcs.Official.WorldUI.WorldMultiLanguageText text) { text.Localizer = key => key; text.FontProvider = () => Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic"); }
        }
        public void Inject(object value)
        {
            if (value is ECWorldStageView stage) stage.EcEntityBufferEventHandleModule = this;
            if (value is ECPlayableSupporterView playable) { playable.MyPlayableManager = playables.Manager; playable.ServiceProvider = this; }
            if (value is ECSpineShallowEffectStaticView shallow) shallow.MyContainerHandler = this;
            if (value is ECEntityFoucsControllerView focus) focus.MapMyCharacterManager = focusContext;
            if (value is ECClientVisibilityView client) client.EntityClientVisibilityHandlerFactory = visibility.Factory;
        }
        public GameObject Instantiate(GameObject prefab) => instances.Instantiate(prefab);
        public IDisposable Subscribe<T>(ECViewEntityData entity, Action<T> callback) where T : IEcEntityBufferEventContext =>
            ((NativeMap14SharedViewEntity)entity).Stage.Subscribe((Action<EntityWorldStageUpdateEventMessage>)(object)callback);
        public IDisposable SubscribeUpdate(Action<ECViewFrameUnit> callback) { updates += callback; return new Lease(() => updates -= callback); }
        public IDisposable SubscribePreLateUpdate(Action<ECViewFrameUnit> callback) { lates += callback; return new Lease(() => lates -= callback); }
        public Action OnUpdate;
        public void UpdateFrames() { OnUpdate?.Invoke(); updates?.Invoke(default); } public void LateFrames() => lates?.Invoke(default);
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
        public void RegisterContainer(ClientContainer container, IClientEntityContainer source) { if (container != MyContainer || source != state) throw new InvalidOperationException("Native story container registration differs."); }
        public void UnregisterContainer() { }
        public IDisposable SubscribeLowMemory(Action callback)
        {
            Application.LowMemoryCallback listener = () => callback(); Application.lowMemory += listener;
            return new Lease(() => Application.lowMemory -= listener);
        }
        public IDisposable Subscribe(TimeSpan interval, Action callback)
        {
            var coroutine = MyContainer.StartCoroutine(Repeat((float)interval.TotalSeconds, callback));
            return new Lease(() => { if (MyContainer) MyContainer.StopCoroutine(coroutine); });
        }
        static IEnumerator Repeat(float seconds, Action callback)
        { var wait = new WaitForSecondsRealtime(seconds); while (true) { yield return wait; callback(); } }
        public bool IsShowTipDot => true; public bool TempLimitShowTip => Zjcs.Official.PartnersUI.TipDotSystem.sTempLimitShowTip;
        public Action OnTipDotShowChanged { get; set; }
        public SafeAction OnTipDotSystemInited { get; set; } public SafeAction OnTipDotSystemPreClear { get; set; }
        public TipDotGraphType? GetGraphType(string graph) => null;
        public bool LinkNodeStateChange(TipDotNodeKey key, GameObject owner, Action<TipDotStateInfo> callback) => throw new InvalidOperationException("Exclusive NPC must not be added to the original shared map entity dictionary.");
        public bool UnlinkNodeStateChange(TipDotNodeKey key, GameObject owner, Action<TipDotStateInfo> callback)
        { if (!key.Equals(default(TipDotNodeKey))) throw new InvalidOperationException("Exclusive NPC unexpectedly linked a shared tip graph."); return false; }
        public bool IsLeader => (bool)world.Assemblies.Shared.GetType("MeManager", true).GetProperty("IsLeader").GetValue(world.Assemblies.Shared.GetType("MeManager", true).GetProperty("Instance").GetValue(null));
        public long MainPlayerId => (long)NativeMap14SharedPrefabs.Get(player, "Id");
        public bool IsMapForbidLowMemoryDeal() => (bool)functionDisablePolicy.GetType().GetMethod("IsMapForbidLowMemoryDeal").Invoke(functionDisablePolicy, null);
        ECViewEntityData IEntityTipDotQueries.GetEntity(EcEntityIdentifier id)
        {
            var original = world.Root.Container.GetType().GetMethod("GetEntity", new[] { world.Assemblies.CommonType("EcEntityIdentifier") }).Invoke(world.Root.Container,
                new[] { Activator.CreateInstance(world.Assemblies.CommonType("EcEntityIdentifier"), id.ContainerId, id.EntityId) });
            return original == null ? null : previousTip?.GetEntity(id) ?? state.Wrap(original);
        }
        public int GetContainerClassId(ECViewEntityData entity) => world.Data.MapClassId;
        public Pos2d GetPosition(ECViewEntityData entity) => ((NativeMap14SharedViewEntity)entity).Grid.Pos;
        public string GetEntityTag(ECViewEntityData entity) => States.StoryContext.GetEntityTag(entity);
        public EntityTipDotExtendInfo GetExtendInfo(int classId) => previousTip != null ? previousTip.GetExtendInfo(classId) : throw new InvalidOperationException("Map tip context is absent.");
        public EntityTipDotMapInfo GetMapInfo(int id) => new EntityTipDotMapInfo { MapGroupId = map.GetMapGroupId(id) };
        public string GetReddotGraphName(ECViewEntityData entity, int group, int mapId, string tag) => previousTip != null ? previousTip.GetReddotGraphName(entity, group, mapId, tag) : throw new InvalidOperationException("Map tip context is absent.");
        public void Dispose()
        {
            if (Destroying) return;
            Destroying = true;
            root.SetActive(false);
            ClearActors();
            MyContainer.RemoveAllEntities();
            Loader?.Dispose(); displayLowMemorySubscription.Dispose(); displays.Dispose(); index.Dispose(); instanceScope.Dispose();
            if (ReferenceEquals(EntityTipDotServices.Queries, this)) EntityTipDotServices.Queries = previousTip;
            state?.Dispose();
            Object.Destroy(root); Object.Destroy(staging);
        }
    sealed class Bootstrap : IEntityLoadHandler
    {
        readonly NativeStoryNpcScope host; public Bootstrap(NativeStoryNpcScope host) { this.host = host; }
        public IEnumerator LoadForInit(Action<NativeEntity> callback)
        {
            var root = new GameObject("Actual map-root data presentation boundary"); root.transform.SetParent(host.EntitySlot, false);
            var actor = root.AddComponent<NativeEntity>(); actor.Bind(host.MyContainer, host.Container.RootEntity, false); callback(actor); yield break;
        }
        public void CreateMyEntity(ECViewEntityData entity, bool fresh, Action<NativeEntity> callback) => host.Loader.CreateMyEntity(entity, fresh, callback);
        public void PreLoadGameObject(int id, Action<NativeEntity> callback = null) => host.Loader.PreLoadGameObject(id, callback);
        public void OnBeforeRemoveAllEntities() => host.Loader.OnBeforeRemoveAllEntities();
        public void DestroyMyEntity(NativeEntity entity)
        {
            if (ReferenceEquals(entity.Entity, host.Container.RootEntity)) Object.Destroy(entity.gameObject);
            else host.Loader.DestroyMyEntity(entity);
        }
        public void Dispose() { }
    }
    sealed class Lease : IDisposable { Action release; public Lease(Action release = null) { this.release = release; } public void Dispose() { var callback = release; release = null; callback?.Invoke(); } }
    }
    sealed class NativeStoryNpcFrames : MonoBehaviour
    {
        public NativeStoryNpcScope Scope;
        void Update() => Scope?.UpdateFrames();
        void LateUpdate() => Scope?.LateFrames();
    }
}
