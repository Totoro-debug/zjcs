using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.Map13GridVisibility;
using Zjcs.Offline.World.NativeMap14ClientEntities;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;

[InitializeOnLoad]
public static class EntityMapViewsValidation
{
    const string Active = "Zjcs.EntityMapViewsValidation";
    static EntityMapViewsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Current original map view validation").AddComponent<EntityMapViewsRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Active, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Active + ".deadline", float.MaxValue))
                Finish(new TimeoutException("Current original map view validation timed out."));
        };
    }
    public static void Run()
    {
        var work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !Path.GetFullPath(Application.dataPath).StartsWith(Path.GetFullPath(work) + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned validation project required.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        SessionState.SetFloat(Active + ".deadline", (float)EditorApplication.timeSinceStartup + 180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Active, false);
        if (error == null) Debug.Log("CURRENT_ENTITY_MAP_VIEWS_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class EntityMapViewsRunner : MonoBehaviour
{
    int errors;
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    static void Field(object value, string name, object data) => value.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(value, data);
    static object Component(MainlineSharedWorld world, object entity, string name) => entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(entity, new object[] { world.Assemblies.CommonType(name) });
    void OnLog(string text, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    void OnDestroy() { Application.logMessageReceived -= OnLog; }
    IEnumerator Start()
    {
        Application.runInBackground = true; AudioListener.volume = 0;
        Application.logMessageReceived += OnLog;
        var steps = Steps(); var stack = new Stack<IEnumerator>(); stack.Push(steps);
        while (stack.Count > 0)
        {
            object current;
            try
            {
                var top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; }
                current = top.Current;
                if (current is IEnumerator nested && !(current is CustomYieldInstruction)) { stack.Push(nested); continue; }
            }
            catch (Exception e) { EntityMapViewsValidation.Finish(e); yield break; }
            yield return current;
        }
        EntityMapViewsValidation.Finish(errors == 0 ? null : new Exception("Map view checks emitted " + errors + " errors."));
    }
    IEnumerator Steps()
    {
        using var world = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
        var load = world.Load(); while (load.MoveNext()) yield return load.Current;
        var rootEntity = NativeMap14SharedPrefabs.Get(world.Root.Container, "RootEntity");
        var originalGround = Component(world, rootEntity, "GridGroundComponent");
        var ground = new SharedMapMovementGround(world.Assemblies, originalGround);
        Pos2d? wet = null, dry = null, overlay = null;
        var masks = new Dictionary<int, int>();
        for (int y = 0; y < 100; y++) for (int x = 0; x < 100; x++)
        {
            var point = new Pos2d(x, y); int mask = ground.GetGridMask(point);
            masks[mask] = masks.TryGetValue(mask, out int count) ? count + 1 : 1;
            if (!wet.HasValue && (mask & (8 | 64)) != 0) wet = point;
            if ((mask & 1) != 0 && (mask & (8 | 64)) == 0)
            { if (!dry.HasValue) dry = point; else if (!overlay.HasValue) overlay = point; }
        }
        Debug.Log("Original island ground masks: " + string.Join(", ", masks.Select(pair => pair.Key + "=" + pair.Value)));
        Require(dry.HasValue && overlay.HasValue, "Actual original island dry terrain is available");
        using var state = new NativeMap14ClientEntityState(world.Assemblies, world.Root, world.Data, world.Configuration, 731, () => false);
        var data = state.Instantiate(state.GetCommonPrefab(8402)); state.SetContainer(data, state);
        state.SetIdentifier(data, new EcEntityIdentifier(-1, -1)); state.Grid(data).Pos = overlay.Value; state.Awake(data);
        var native = (NativeMap14SharedViewEntity)data;
        NativeMap14NpcComponentBindings.Bind(world.Assemblies, native);
        NativeMap14NpcComponentBindings.Bind(world.Assemblies, native);
        native.Grid.Original.GetType().GetMethod("Start", Type.EmptyTypes).Invoke(native.Grid.Original, null);
        // The island has no fordable water. Exercise its actual original grid
        // overlay rules with a fixture-owned NPC, then restore the original body.
        native.Grid.OverrideBodyGridData(new Pos2d(0, 0), new GridTransformComponentBodyPosInfo {
            Pos = new Pos2d(0, 0), GroundType = GroundType.Water, OverrideGroundType = true });
        wet = overlay;
        Require((ground.GetGridMask(wet.Value) & 8) != 0, "Original NPC overlay creates the isolated wet test tile");
        Vector3 Position(Pos2d grid) => (Vector3)originalGround.GetType().GetMethod("GridToPos", new[] { world.Assemblies.CommonType("Pos2d") })
            .Invoke(originalGround, new[] { Activator.CreateInstance(world.Assemblies.CommonType("Pos2d"), grid.X, grid.Y) });
        Require(ground.PosToGrid(Position(wet.Value)) == wet.Value, "Original ground coordinate round trip");
        var slot = new GameObject("Actual container coordinate frame"); slot.transform.position = new Vector3(13, -7, 2); slot.transform.localScale = new Vector3(2, 3, 1);
        var container = slot.AddComponent<ClientContainer>(); container.myEntitySlot = slot.transform; container.MyContainerHandler = new Registry();
        var queries = new Queries { MyContainer = container, GridGround = ground };
        var subject = new GameObject("Sensor subject"); subject.transform.SetParent(slot.transform, false);
        var sensor = new MovementSensor(subject.transform, queries);
        int groundEvents = 0, starts = 0, stops = 0;
        sensor.BindStandingGroundChanged(_ => groundEvents++); sensor.BindStartMoving(() => starts++); sensor.BindStopMoving(() => stops++);
        sensor.Update(); Require(groundEvents == 0, "Original zero-position early return precedes the initial ground query");
        yield return new WaitForSeconds(.06f);
        subject.transform.localPosition = Position(wet.Value); sensor.Update();
        Require(groundEvents == 1 && (sensor.StandingGroundType == GroundType.Water || sensor.StandingGroundType == GroundType.Shallow), "Original sensor reads the actual wet tile");
        var previousType = sensor.StandingGroundType; subject.transform.localPosition = Position(dry.Value); sensor.Update();
        Require(sensor.StandingGroundType == previousType, "Original update throttle retains the previous sample");
        yield return new WaitForSeconds(.06f); sensor.Update(); Require(groundEvents == 2 && sensor.StandingGroundType == GroundType.None, "Original water-to-dry notification");
        var automatic = new MovementSensor(subject.transform, queries, true);
        automatic.Update(); Require(automatic.StandingGroundType == GroundType.None, "Automatic mode uses the owning container transform");
        subject.transform.localPosition = Position(wet.Value);
        var shader = AssetDatabase.LoadAssetAtPath<Shader>("Assets/Game/Runtime/Official/ProfessionUI/SceneCharacterSkeletonDye2D.shader");
        Require(shader, "Existing original character material shader"); var material = new Material(shader);
        var shallow = new SpineShallowController(subject.transform, queries, new[] { material });
        shallow.Update(); Require(material.IsKeywordEnabled("_FORDING"), "Original wet material keyword");
        yield return new WaitForSeconds(.06f); subject.transform.localPosition = Position(dry.Value); shallow.Update();
        Require(!material.IsKeywordEnabled("_FORDING"), "Original dry material keyword");
        yield return new WaitForSeconds(.06f); subject.transform.localPosition = Position(wet.Value); shallow.Update();
        shallow.Release(); Require(!material.IsKeywordEnabled("_FORDING"), "Release restores the material keyword");

        native.Grid.RevertBodyGridData(new Pos2d(0, 0));
        var posType = world.Assemblies.CommonType("Pos2d");
        var bodyPosition = Activator.CreateInstance(posType, native.Grid.Pos.X, native.Grid.Pos.Y);
        object Body() => native.Grid.Original.GetType().GetMethod("GetBodyGridData", new[] { posType }).Invoke(native.Grid.Original, new[] { bodyPosition });
        var initialBody = Body();
        var rootObject = new GameObject("Original NPC root markers");
        var npcMarker = rootObject.AddComponent<MyWorldNpc>(); var lockMarker = rootObject.AddComponent<MyEntityLock>();
        var extraMarker = rootObject.AddComponent<MyEntityExtraData>(); rootObject.AddComponent<MyEntityFoucsController>();
        rootObject.AddComponent<MyEntity>().Bind(container, native, true);
        Require(npcMarker.Component != null && lockMarker.Component != null && extraMarker.Component != null
            && npcMarker.Info != null && lockMarker.Info != null && extraMarker.Info != null
            && ReferenceEquals(npcMarker.Component.Original, Component(world, native.Original, "WorldNpcComponent"))
            && ReferenceEquals(npcMarker.Info, NativeMap14SharedPrefabs.Get(npcMarker.Component.Original, "_Info")),
            "Original NPC root markers bind the same original component and live info");
        var visibility = new Visibility();
        var display = new GameObject("Native NPC view boundary"); display.transform.SetParent(subject.transform, false);
        var bridge = new Bridge { GameObject = display, ClientVisibilitySupporter = visibility };
        var groundView = new ECEntityOverrideGroundTypeByVisibility();
        Field(groundView, "mIsShowComponentBodyPosInfos", new List<GridTransformComponentBodyPosInfo> {
            new GridTransformComponentBodyPosInfo { Pos = new Pos2d(0, 0), GroundType = GroundType.None, OverrideGroundType = true } });
        ((IECView)groundView).Init(bridge); ((IECView)groundView).Load(native, false);
        Require(!ReferenceEquals(Body(), initialBody) && visibility.Listeners == 1, "Showing installs the NPC's original body override and subscribes once");
        visibility.SetForceVisible(false); Require(ReferenceEquals(Body(), initialBody), "Hiding restores the actual original body data");
        visibility.SetForceVisible(true); Require(!ReferenceEquals(Body(), initialBody), "Showing restores the override");
        ((IECView)groundView).Unload(); Require(visibility.Listeners == 0, "Ground view unload releases its listener");

        var transform = subject.AddComponent<MyTransform>();
        var locked = new GameObject("Original locked child"); locked.transform.SetParent(subject.transform, false);
        locked.transform.localScale = new Vector3(-2, 3, -4);
        var locker = new ECTransformLockerView(); Field(locker, "mLockTransform", locked.transform);
        ((IECView)locker).Init(bridge); ((IECView)locker).Load(native, false);
        transform.Rotation = Quaternion.Euler(0, 0, 47);
        Require(Mathf.Abs(Quaternion.Dot(locked.transform.rotation, Quaternion.identity)) > .99999f, "Original rotation callback locks world rotation");
        // The original scale callback adjusts signs only. A mirrored ancestor
        // can affect world rotation; it does not perform another rotation reset.
        transform.Scale = new Vector3(-1, 2, -3);
        Require(locked.transform.localScale == new Vector3(-2, 3, -4), "Original scale sign compensation");
        ((IECView)locker).Unload(); var retained = locked.transform.localScale; transform.Scale = Vector3.one;
        Require(locked.transform.localScale == retained, "Transform view unload releases scale callbacks");
        Debug.Log("Verified original map coordinates/masks, movement timing, water keyword, actual shared NPC ground override/show/hide and transform callback teardown.");
        native.Grid.RevertBodyGridData(new Pos2d(0, 0));
        native.Grid.Original.GetType().GetMethod("End").Invoke(native.Grid.Original, new object[] { null });
        Destroy(material); Destroy(rootObject); Destroy(subject); Destroy(slot); yield return null;
    }
    sealed class Queries : IMapMovementContainer { public ClientContainer MyContainer { get; set; } public IMapMovementGround GridGround { get; set; } }
    sealed class Registry : IMyContainerHandler
    {
        public ClientContainer MyContainer => null; public IClientEntityContainer Container => null; public EntityGridGroundData GridGround => null;
        public MyEntity MyRootEntity => null; public ECViewEntityData RootEntity => null;
        public void RegisterContainer(ClientContainer value, IClientEntityContainer source) { } public void UnregisterContainer() { }
    }
    sealed class Visibility : IClientVisibilitySupporter
    {
        public bool IsVisible { get; private set; } = true;
        Action changed; public int Listeners => changed?.GetInvocationList().Length ?? 0;
        public event Action OnVisibleUpdate { add => changed += value; remove => changed -= value; }
        public event Action OnShow { add { } remove { } } public event Action OnHide { add { } remove { } }
        public void SetForceVisible(bool value) { IsVisible = value; changed?.Invoke(); }
        public bool SetEntityVisible(int key, bool value) { SetForceVisible(value); return value; }
        public void ResetVisibility() => SetForceVisible(true); public void Register(ECViewEntityBinding owner) { } public void Unregister() { }
        public bool NeedStop() => false; public IEntityFadeAnimationSupporter GetFadeAnimationSupporter() => null;
    }
    sealed class Bridge : IECViewBridge
    {
        public IServiceProvider ServiceProvider => null; public CancellationToken DestroyCancellationToken => CancellationToken.None;
        public GameObject GameObject { get; set; } public IClientVisibilitySupporter ClientVisibilitySupporter { get; set; }
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge => null;
        public long StartCoroutine(IEnumerator execution) => throw new NotSupportedException(); public void StopCoroutine(long id) => throw new NotSupportedException();
        public T GetView<T>() where T : class, IECView => null;
    }
}
