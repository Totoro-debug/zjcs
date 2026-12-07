using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.HomeActorGraphs;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEnvironmentTime;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeNavigation;
using Zjcs.Official.HomeUI;
using Zjcs.Offline.BattleNativePlayables;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    // Local service boundary. All decisions, movement, channels and action nodes
    // execute the shared original implementation against actual scene entities.
    public sealed class HomePlayerGraphRuntime : IHomeBehaviourServiceCenter, IHomeActorGraphLoader,
        IHomeActorRenderStateService, IHomeGraphPlayableManager, IHomeGraphActionEventPublisher,
        IHomeGraphHomeData, IHomeGraphPlayerData, Zjcs.Official.HomeActorGraphs.IHomeEnvironmentManager,
        Zjcs.Official.HomeEntityBindings.IHomeEntityManager, IHomeEntityDataAgent, IDisposable
    {
        [Serializable] public sealed class Configuration
        {
            public string DefaultSpace, DefaultRoute;
            public HomeDayTime PutOnSleepClothes, PutOffSleepClothes;
            public Preset[] ActorRenderPresets;
            public Ground[] Grounds;
        }
        [Serializable] public sealed class Preset { public string PresetId, SortingLayerName; public int SortingOrder; }
        [Serializable] public sealed class Ground { public string Name; public Binding[] Bindings; }
        [Serializable] public sealed class Binding { public string Fields; public Pose[] Chain; }
        [Serializable] public sealed class Pose { public string Name; public Vector3 Position, Scale; public Quaternion Rotation; }
        sealed class Lease : IHomeActionGraphOperationHandle
        {
            public HomeActionGraph Result { get; }
            public Lease(HomeActionGraph graph) { Result = graph; }
            public void Release(bool tryUnloadAsset) { } // The enclosing catalog owns shared graph objects.
        }
        readonly Configuration configuration;
        readonly HomeActorGraphCatalog graphs;
        readonly HomeActionBehaviourCatalog behaviours;
        readonly IHomeEntityDataAgent entities;
        readonly Func<string> groundName;
        readonly Func<Sex> sex;
        readonly Func<Zjcs.Official.ProfessionUI.Profession> baseProfession;
        readonly Func<EFurniture, bool> furniture;
        readonly Func<bool> limited;
        readonly Action<ActionEventData> publish;
        readonly HomeEnvironmentView environment;
        readonly Transform parent;
        readonly List<HomeBindingAuthoring> bindings = new List<HomeBindingAuthoring>();
        readonly List<GameObject> groundRoots = new List<GameObject>();
        readonly HomeActorHostRegistry registry = new HomeActorHostRegistry();
        readonly HomeRuntimeBindingCacheService cache;
        readonly HomeNavigatorService navigation;
        readonly OfflineBattleNativePlayableScope playables;
        string boundGround;
        bool disposed;
        public HomePlayerGraphHost Host { get; }

        public HomePlayerGraphRuntime(HomePlayerActorView view, HomeEnvironmentView environment,
            IHomeEntityDataAgent entities, Func<string> groundName, Func<Sex> sex,
            Func<Zjcs.Official.ProfessionUI.Profession> baseProfession,
            Func<EFurniture, bool> furniture, Func<bool> limited, Action<ActionEventData> publish,
            Action<string, Zjcs.Official.HomeModelEnvironment.BehaviourActTiming, bool> notify,
            Func<HomeActorRenderState, HomeActorRenderState> mapRenderState)
        {
            this.environment = environment; this.entities = entities; this.groundName = groundName;
            this.sex = sex; this.baseProfession = baseProfession ?? throw new ArgumentNullException(nameof(baseProfession));
            this.furniture = furniture; this.limited = limited; this.publish = publish;
            parent = view.Transform.parent;
            var data = Resources.Load<TextAsset>("Home/ActorGraphs/player-host");
            if (!data) throw new InvalidOperationException("Original Home player host configuration is missing.");
            configuration = JsonUtility.FromJson<Configuration>(data.text);
            try
            {
                graphs = HomeActorGraphCatalog.Load();
                behaviours = ScriptableObject.CreateInstance<HomeActionBehaviourCatalog>();
                var schedule = Resources.Load<TextAsset>("Home/ActorSchedule/player-catalog");
                if (!schedule) throw new InvalidOperationException("Original Home player schedule is missing.");
                JsonUtility.FromJsonOverwrite(schedule.text, behaviours);
                cache = new HomeRuntimeBindingCacheService(this);
                navigation = new HomeNavigatorService(registry, cache);
                playables = new OfflineBattleNativePlayableScope(parent, null);
                RefreshBindings();
                Host = new HomePlayerGraphHost(view, this, this,
                    (HomeDecisionGraph)graphs.Load(graphs.PlayerDecisionGraphKey), behaviours,
                    configuration.DefaultSpace, configuration.DefaultRoute,
                    configuration.PutOnSleepClothes, configuration.PutOffSleepClothes, notify, mapRenderState);
                environment.OnRefreshDay += Host.OnRefreshDay;
                Host.Enable();
            }
            catch { Dispose(); throw; }
        }
        public void RefreshBindings()
        {
            string name = groundName();
            if (boundGround != name)
            {
                Ground ground = configuration.Grounds.Single(value => value.Name == name);
                foreach (var root in groundRoots) { root.SetActive(false); Object.Destroy(root); }
                groundRoots.Clear(); bindings.Clear();
                foreach (var binding in ground.Bindings)
                {
                    Transform cursor = parent;
                    for (int i = binding.Chain.Length - 1; i >= 0; i--)
                    {
                        var pose = binding.Chain[i];
                        var node = new GameObject(pose.Name);
                        if (i == binding.Chain.Length - 1) groundRoots.Add(node);
                        node.transform.SetParent(cursor, false);
                        node.transform.localPosition = pose.Position; node.transform.localRotation = pose.Rotation;
                        node.transform.localScale = pose.Scale; cursor = node.transform;
                    }
                    var authoring = cursor.gameObject.AddComponent<HomeBindingAuthoring>();
                    var fields = JObject.Parse(binding.Fields);
                    foreach (string key in new[] { "m_GameObject", "m_Enabled", "m_Script", "m_Name" }) fields.Remove(key);
                    JsonUtility.FromJsonOverwrite(fields.ToString(), authoring); bindings.Add(authoring);
                }
                boundGround = name;
            }
            cache.MarkDirty();
        }
        public void Tick()
        {
            if (disposed) return;
            playables.Tick(environment.PlayableDeltaTime);
            Host.Tick(); playables.LateTick();
        }
        public IHomeEntityDataAgent EntityDataAgent => this;
        public void GetDatas<T>(List<T> target) where T : HomeEntityData
        {
            entities.GetDatas(target);
            foreach (var binding in bindings) if (binding is T value) target.Add(value);
        }
        public IHomeActorHostRegistry ActorHostRegistry => registry;
        public IHomeNavigatorService NavigatorService => navigation;
        public IHomeActorRenderStateService ActorRenderStateService => this;
        public IHomeRuntimeBindingCacheService RuntimeBindingCacheService => cache;
        public IHomeGraphPlayableManager PlayableManager => this;
        public IHomeGraphHomeData HomeData => this;
        public IHomeGraphPlayerData PlayerData => this;
        public Sex Sex => sex();
        public Zjcs.Official.ProfessionUI.Profession BaseProfession => baseProfession();
        public bool HasFurniture(EFurniture type) => furniture(type);
        public Zjcs.Official.HomeActorGraphs.IHomeEnvironmentManager HomeEnvironmentManager => this;
        public IHomeGraphActionEventPublisher ActionEventPublisher => this;
        public Func<int, int, int> RandomRange => UnityEngine.Random.Range;
        public bool IsPlaying => Application.isPlaying;
        public bool? MainPlayerNaturalTimeLimited => limited();
        public HomeDayTime StageHomeDayTime => environment.StageHomeDayTime;
        public HomeDateTime HomeDateTime => environment.HomeDateTime;
        public float HomeRuntimeSeconds => environment.HomeRuntimeSeconds;
        public float PlayableDeltaTime => environment.PlayableDeltaTime;
        public float HomeTimeScaleRuntime => environment.HomeTimeScaleRuntime;
        public string CurrentPlayerBehaviour { get; set; } = string.Empty;
        public void Publish(ActionEventData value) => publish(value);
        public Object Play(GameObject prefab, GameObject source, GameObject target) => playables.Play(prefab, source, target);
        public IHomeActionGraphOperationHandle LoadActionGraph(string guid) => new Lease((HomeActionGraph)graphs.Load(guid));
        public HomeServiceResult<HomeActorRenderState> ResolvePresetState(string id)
        {
            if (string.IsNullOrEmpty(id)) return HomeServiceResult<HomeActorRenderState>.Success(default);
            var preset = configuration.ActorRenderPresets.FirstOrDefault(value => string.Equals(value.PresetId, id, StringComparison.Ordinal));
            return preset == null ? HomeServiceResult<HomeActorRenderState>.Failure(HomeFailureReason.TargetInvalid)
                : HomeServiceResult<HomeActorRenderState>.Success(new HomeActorRenderState { SortingLayerName = preset.SortingLayerName, SortingOrder = preset.SortingOrder });
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            if (Host != null) environment.OnRefreshDay -= Host.OnRefreshDay;
            Host?.Dispose(); playables?.Dispose(); graphs?.Dispose(); Object.Destroy(behaviours);
            foreach (var root in groundRoots) { root.SetActive(false); Object.Destroy(root); }
            groundRoots.Clear(); bindings.Clear();
        }
    }
}
