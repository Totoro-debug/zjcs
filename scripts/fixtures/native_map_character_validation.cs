using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapRootViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14ClientComponents;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMapCharacterPresentation;
using Object = UnityEngine.Object;
using MyEntity = Zjcs.Official.EntityLifecycle.MyEntity;
using MapType = Zjcs.Official.MapCharacterViews.MapType;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;

[InitializeOnLoad]
public static class NativeMapCharacterValidation
{
    const string Key = "Zjcs.NativeMapCharacterValidation";
    static NativeMapCharacterValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Native character contract check").AddComponent<NativeMapCharacterValidationRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", float.MaxValue))
                Finish(new TimeoutException());
        };
    }
    public static void Run()
    {
        SessionState.SetBool(Key, true); SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 240);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error == null) Debug.Log("NATIVE_MAP_CHARACTER_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}
public sealed class NativeMapCharacterValidationIcon : MonoBehaviour, IMapCharacterIcon
{
    public readonly List<string> Events = new List<string>();
    public IProfessionInfoTarget Target;
    public void Init(IProfessionInfoTarget target, bool keepUpdate = true, bool forceShowStatus = false)
    {
        if (keepUpdate || !forceShowStatus) throw new InvalidOperationException("Original map icon initialization flags");
        Target = target; Events.Add("icon-init");
    }
    public void ResetInitState() { Events.Add("icon-reset"); }
}
public sealed class NativeMapCharacterValidationRunner : MonoBehaviour
{
    Exception error;
    void OnEnable() => Application.logMessageReceived += OnLog;
    void OnDisable() => Application.logMessageReceived -= OnLog;
    void OnLog(string message, string stack, LogType type)
    { if (error == null && (type == LogType.Exception || type == LogType.Error || type == LogType.Assert)) error = new Exception(message + "\n" + stack); }
    IEnumerator Start()
    {
        var stack = new Stack<IEnumerator>(); stack.Push(Check());
        while (stack.Count > 0)
        {
            object next;
            try { if (!stack.Peek().MoveNext()) { stack.Pop(); continue; } next = stack.Peek().Current; }
            catch (Exception failure) { NativeMapCharacterValidation.Finish(failure); yield break; }
            if (next is IEnumerator nested) { stack.Push(nested); continue; }
            yield return next;
        }
        NativeMapCharacterValidation.Finish(error);
    }
    static void Need(bool result, string reason) { if (!result) throw new InvalidOperationException(reason); }
    static void Field(object owner, string name, object value)
    {
        for (Type type = owner.GetType(); type != null; type = type.BaseType)
        {
            var field = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
            if (field == null) continue; field.SetValue(owner, value); return;
        }
        throw new MissingFieldException(owner.GetType().FullName, name);
    }
    static object Get(object owner, string name) => NativeMap14SharedPrefabs.Get(owner, name);
    IEnumerator Check()
    {
        Application.runInBackground = true; AudioListener.volume = 0;
        using var world = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
        var loading = world.LoadClient(_ => 1, 21); while (loading.MoveNext()) yield return loading.Current;
        var save = new OfflineMainlineSave(); save.Player.CharacterCreated = true; save.Player.CharacterName = "Isolated character";
        save.Player.Level = 1; save.Player.SubRank = 1; save.Player.InitialWeaponType = 201;
        save.Player.Wardrobe.Sex = 1; save.Player.Wardrobe.Profession = 1;
        save.Player.ProfessionLevels.Add(new OfflineProfessionLevel { Profession = 1, Level = 1 });
        var points = ((IDictionary)Get(world.Data.Placement, "MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(r => r, _ => 0);
        save.World.Maps.Add(new OfflineMapProgress { MapClassId = 10, Regions = points.Keys.Select(r => new OfflineRegionProgress { Region = r }).ToList() });
        var player = MainlineSharedPlayerProjection.Create(world, save, 731, _ => points);
        world.StartClient(player, 23, 22);
        var native = world.ClientCharacter;
        var entities = new Dictionary<object, NativeMap14SharedViewEntity>();
        NativeMap14SharedViewEntity Lookup(object original)
        {
            if (!entities.TryGetValue(original, out var item))
            { item = new NativeMap14SharedViewEntity(world.Assemblies, original, Lookup); entities.Add(original, item); }
            return item;
        }
        var viewData = Lookup(native);
        var clients = new NativeMap14ClientComponentBindings(world.Assemblies); clients.Bind(viewData);
        var target = new Target();
        var bindings = new NativeMapCharacterStateBindings(world.Assemblies, Lookup, original => {
            Need(ReferenceEquals(original, Get(Component(native, "CharacterComponent"), "TargetData")), "Original actor target identity");
            target.Original = original; return target;
        });
        object Component(object ent, string name) => ent.GetType().GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(ent, new[] { world.Assemblies.CommonType(name) });
        bindings.Bind(viewData); bindings.Bind(viewData);
        var projected = viewData.GetComponent<IMapCharacter>();
        var source = Component(native, "WorldMapCharacterComponent");
        Need(projected.Entity == viewData && projected.Character.PlayerId == 731 && projected.GridTransform.Pos.X == 23
            && projected.Container.ClassId == 10 && ReferenceEquals(projected.ComponentInfo, Get(source, "_Info")), "Original component, identity, grid, info and container projection");
        var members = new List<IMapCharacter>();
        Need(projected.TryGetTeamAllMembers(ref members) && members.Count == 1 && ReferenceEquals(members[0], projected), "Original solo team query preserves character identity");
        var calls = new List<string>();
        Action<PlayerStatus, PlayerStatus> first = (pre, now) => calls.Add("a:" + pre + ":" + now);
        Action<PlayerStatus, PlayerStatus> second = (pre, now) => calls.Add("b:" + pre + ":" + now);
        projected.OnPlayerStatusUpdate += first; projected.OnPlayerStatusUpdate += second; projected.OnPlayerStatusUpdate += first;
        projected.OnPlayerStatusUpdate -= first;
        SetStatus(1); Need(calls.SequenceEqual(new[] { "a:Normal:Die", "b:Normal:Die" }), "Source enum event order and last duplicate removal");
        SetStatus(1); Need(calls.Count == 2, "Source repeated status suppresses duplicate event");
        projected.OnPlayerStatusUpdate -= first; projected.OnPlayerStatusUpdate -= second; SetStatus(0);
        void SetStatus(int status) => NativeMap14SharedPrefabs.Set(source, "PlayerStatus", Enum.ToObject(world.Assemblies.CommonType("PlayerStatus"), status));
        var owner = new GameObject("View contracts only; full 3001 hierarchy is a separate integration"); owner.SetActive(false);
        var entity = owner.AddComponent<MyEntity>(); entity.Entity = viewData;
        var grid = owner.AddComponent<MyGridTransform>(); grid.Bind();
        var myCharacter = owner.AddComponent<MyWorldMapCharacter>(); myCharacter.Bind();
        Need(ReferenceEquals(myCharacter.Component, projected), "Original thin MyWorldMapCharacter binds source component");
        owner.AddComponent<MyMapRegionStatus>().Bind();
        viewData.Grid.AddPosUpdatedReceiver(grid);
        var icon = owner.AddComponent<NativeMapCharacterValidationIcon>();
        var leader = new GameObject("Native team-leader flag contract"); leader.transform.SetParent(owner.transform, false);
        var slot = new GameObject("Native local extension slot contract"); slot.transform.SetParent(owner.transform, false);
        var data = new MyMapCharacterDataSupporter(); Field(data, "mMyIcon", icon); Field(data, "mTeamLeaderGo", leader); Field(data, "mMeSupportSlot", slot.transform);
        var view = new ECWorldMapCharacterView(); Field(view, "mData", data);
        var host = new Host(owner, icon.Events, world, player);
        view.MapMyCharacterManager = host; view.ScreenPlayerOptimizer = host; view.DirectionGuiderDisplayManager = host; view.MapRootManagerProxy = host;
        ((IECView)view).Init(host);
        var fade = host.Fade;
        for (int iteration = 0; iteration < 2; iteration++)
        {
            int receiversBefore = viewData.Grid.ReceiverCount;
            ((IECView)view).Load(viewData, false);
            Need(view.PlayerId == 731 && view.GridMover != null && view.ActionAgentComponent != null && view.MyMapRegionStatus && view.GridPos.X == 23,
                "Source base view binds original character components");
            Need(host.Characters.Count == 1 && host.Guide != null && host.TeamListeners == 1 && viewData.Grid.ReceiverCount == receiversBefore + 1,
                "Source local player registers its manager, direction, team and grid subscriptions");
            Need(icon.Events.TakeLast(5).SequenceEqual(new[] { "guide-add", "initing", "icon-init", "inited", "add" }), "Original load notification order");
            Need(view.GetCharacterRegionLightHandler() != null && slot.transform.childCount == 1, "Original local extension prefab and region-light reference");
            Need(host.Camera == MapCharacterCameraType.Free, "Original solo player chooses free camera");
            Need(view.GetStatusType() == MyMapCharacterStatusType.Normal, "Initial original player state");
            SetStatus(1); Need(view.GetStatusType() == MyMapCharacterStatusType.Die, "Actual source status event refreshes native view");
            view.StartOnlyClientMove(MyMapCharacterStatusType.Walk); SetStatus(0);
            Need(view.GetStatusType() == MyMapCharacterStatusType.Walk, "Client presentation override survives source state update");
            view.EndOnlyClientMove(); Need(view.GetStatusType() == MyMapCharacterStatusType.Normal, "End client override exposes latest source status");
            var mapStatus = typeof(ECWorldMapCharacterView).GetMethod("GetMyStatusType", BindingFlags.Instance | BindingFlags.NonPublic);
            Need((MyMapCharacterStatusType)mapStatus.Invoke(view, new object[] { PlayerStatus.Normal, PlayerStatus.Die }) == MyMapCharacterStatusType.Walk,
                "Living member follows dead team in original walk state");
            host.Leader = 731; host.RaiseTeam(); Need(leader.activeSelf, "Original team leader marker on");
            host.Leader = 732; host.RaiseTeam(); Need(!leader.activeSelf, "Original team leader marker off");
            var agent = new MyMapMainCharacterAgent(view, host); agent.OnStart();
            Need(host.Camera == MapCharacterCameraType.Follow, "Original non-leader camera branch"); agent.OnEnd();
            host.Guide.Borrow(); host.Guide.Borrow(); Need(host.Borrows == iteration + 1, "Source direction UI is borrowed once");
            Need(host.Guide.ItemType == DirectionGuiderItemType.Player && host.Guide.Priority == DirectionGuiderItemPriority.High
                && host.Guide.GetNextShow(new List<IDirectionGuiderItemProvider>()) == null, "Original direction provider selection");
            view.SetModelShowOrder(3); Need(Mathf.Abs(fade.ModelTransform.localPosition.z - .15f) < .00001f, "Original 0.05 model depth ordering");
            int unlockBefore = host.UnlockRequests;
            world.SynchronizeClientCharacter(24, 22);
            Need(host.Dirty.Last().X == 24 && host.UnlockRequests == unlockBefore + 1 && host.LastUnlockMap == 10, "Actual source grid event reaches overlay and original no-interaction request branch");
            ((IECView)view).Unload();
            Need(host.Characters.Count == 0 && host.Guide == null && host.TeamListeners == 0 && viewData.Grid.ReceiverCount == receiversBefore
                && fade.CallbackCount == 0 && fade.ImmediateOut > 0 && icon.Events.Contains("icon-reset"), "Original unload releases every source subscription and fade callback");
            SetStatus(1); Need(view.GetStatusType() == MyMapCharacterStatusType.Normal, "Removed view no longer receives source status"); SetStatus(0);
            world.SynchronizeClientCharacter(23, 22); host.Leader = null;
            yield return null;
            Need(slot.transform.childCount == 0, "Original local extension is destroyed on unload");
        }
        viewData.Grid.RemovePosUpdatedReceiver(grid);
        foreach (var item in entities.Values) item.Dispose();
        Need(viewData.Grid.ReceiverCount == 0, "Projection disposal releases original grid receivers");
        Object.Destroy(owner); Object.Destroy(leader); yield return null;
    }
    sealed class Target : IProfessionInfoTarget
    {
        public object Original;
        public ActorTargetType TargetType => (ActorTargetType)Convert.ToInt32(Get(Original, "TargetType"));
        public long TargetId => (long)Get(Original, "TargetId");
        public long ServerId => Convert.ToInt64(Get(Original, "ServerId"));
        public bool IsNpc => false;
        public string GetFigurePath(Sex sex) => throw new NotSupportedException("Not consumed by the map view");
        public bool CheckActorCanAssist(int playType) => throw new NotSupportedException("Not consumed by the map view");
    }
    sealed class Host : IECViewBridge, IMapMyCharacterManagerProxy, IMapCharacterContext,
        IMapScreenPlayerOptimizer, IDirectionGuiderDisplayManager, IMapCharacterRootContext
    {
        readonly List<string> events; readonly MainlineSharedWorld world; readonly object player;
        public readonly Dictionary<long, IMyMapController> Characters = new Dictionary<long, IMyMapController>();
        public readonly List<Pos2d> Dirty = new List<Pos2d>();
        public readonly FadeSupport Fade;
        public IDirectionGuiderItemProvider Guide; public long? Leader;
        public int Borrows, UnlockRequests, LastUnlockMap; public MapCharacterCameraType Camera;
        Action team;
        public int TeamListeners => team?.GetInvocationList().Length ?? 0;
        public Host(GameObject owner, List<string> events, MainlineSharedWorld world, object player)
        { GameObject = owner; this.events = events; this.world = world; this.player = player; Fade = new FadeSupport(owner.transform); }
        public void RaiseTeam() => team?.Invoke();
        public IMapCharacterContext Context => this;
        public long MainPlayerId => (long)Get(player, "Id");
        public long? TeamLeaderId => Leader;
        public event Action TeamUpdated { add => team += value; remove => team -= value; }
        public void SetCameraType(MapCharacterCameraType value) => Camera = value;
        public MapType GetMapType(int id) => MapType.World;
        public MapRegionStatus GetMapRegionStatus(int id, int region) => (MapRegionStatus)Convert.ToInt32(player.GetType().GetMethod("GetMapRegionStatus").Invoke(player, new object[] { id, region }));
        public int GetRegionMaxProgress(int id, int region) => 0;
        public void UnlockRegionForNoInteraction(int id) { UnlockRequests++; LastUnlockMap = id; }
        public void NotifyMeCharacterIniting(IMyMapController c) => events.Add("initing");
        public void NotifyMeCharacterInited(IMyMapController c) => events.Add("inited");
        public void AddCharacter(long id, IMyMapController c) { events.Add("add"); Characters.Add(id, c); }
        public bool TryGetCharacter(long id, out IMyMapController c) => Characters.TryGetValue(id, out c);
        public void RemoveCharacter(long id) => Characters.Remove(id);
        public void DirtyGrid(Pos2d pos) => Dirty.Add(pos);
        public void Add(IDirectionGuiderItemProvider guide) { events.Add("guide-add"); Guide = guide; }
        public void Remove(IDirectionGuiderItemProvider guide) { Need(ReferenceEquals(Guide, guide), "Direction identity"); guide.Return(); Guide = null; }
        public MapDirectionGuiderConfig GetConfigData(DirectionGuiderItemType type) => new MapDirectionGuiderConfig { ItemUIList = new Component[] { GameObject.transform } };
        public T BorrowItemUI<T>(IDirectionGuiderItemProvider p, Component prefab) where T : Component { Borrows++; return (T)(Component)GameObject.transform; }
        public void ReturnItemUI(Component item) { Need(item == GameObject.transform, "Direction return identity"); }
        public T GetEcView<T>() where T : class, IECView
        {
            var spawner = new ECMapCharacterSpawnerView();
            var prefab = Resources.Load<GameObject>("Map10/Native/Root/10-character-extension"); Need(prefab, "Current original local extension prefab");
            Field(spawner, "mMeMapCharacterExtendSupportPrefab", prefab.GetComponent<MeMapCharacterExtendSupport>());
            return spawner as T ?? throw new NotSupportedException();
        }
        public MeMapCharacterExtendSupport Instantiate(MeMapCharacterExtendSupport prefab, Transform parent, bool keepWorld) => Object.Instantiate(prefab, parent, keepWorld);
        public IServiceProvider ServiceProvider => null;
        public CancellationToken DestroyCancellationToken => default;
        public GameObject GameObject { get; }
        public IClientVisibilitySupporter ClientVisibilitySupporter => null;
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge => Fade;
        public long StartCoroutine(IEnumerator execution) => throw new NotSupportedException();
        public void StopCoroutine(long id) => throw new NotSupportedException();
        public T GetView<T>() where T : class, IECView => null;
    }
    // Explicit view boundaries; no replacement game UI or rendering is created.
    sealed class FadeSupport : IEntityFadeAnimationBridge, IEntityFadeAnimationSupporter
    {
        Action completed; public int ImmediateOut;
        public FadeSupport(Transform model) { ModelTransform = model; }
        public int CallbackCount => completed?.GetInvocationList().Length ?? 0;
        public IEntityFadeAnimationSupporter EntityFadeAnimationSupporter => this;
        public Transform ModelTransform { get; }
        public bool IsIn { get; private set; }
        public void FadeIn(float durationS = -1, bool hasEvent = true, int priority = 0) { IsIn = true; }
        public void ImmediateFadeIn(bool hasEvent = true, int priority = 0) { IsIn = true; }
        public void FadeOut(float durationS = -1, bool hasEvent = true, int priority = 0) { IsIn = false; }
        public void ImmediateFadeOut(bool hasEvent = true, int priority = 0) { IsIn = false; ImmediateOut++; }
        public void AddOnFadeInCompletedEvent(Action cb) => completed += cb;
        public void RemoveOnFadeInCompletedEvent(Action cb) => completed -= cb;
        public void AddOnFadeOutStartEvent(Action cb) { } public void RemoveOnFadeOutStartEvent(Action cb) { }
        public void AddOnFadeOutCompletedEvent(Action cb) { } public void RemoveOnFadeOutCompletedEvent(Action cb) { }
        public void AddOnFadeInStartEvent(Action cb) { } public void RemoveOnFadeInStartEvent(Action cb) { }
        public void ResetFadeAnimation() { }
    }
}
