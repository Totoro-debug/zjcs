using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Threading;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.World.NativeTerrain.Common;

// The lookup, grid and playback recorder are explicit host boundaries. The
// actual current official chained view creates, positions and releases anchors.
public static class CurrentChainedHitViewValidation
{
    const string Pending = "CurrentChainedHitViewValidation.Pending";
    [InitializeOnLoadMethod] static void Install()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Pending, false))
                EditorApplication.delayCall += Begin;
        };
    }
    public static void Run() { SessionState.SetBool(Pending, true); EditorApplication.EnterPlaymode(); }
    sealed class Data : ECViewEntityData
    {
        public object Component;
        public override int ClassId => 10821;
        public override EcEntityIdentifier Id => new EcEntityIdentifier(1, 2);
        public override T GetComponent<T>() => Component is T value ? value : default;
    }
    sealed class Skill : FightSkillComponent
    {
        public override EcEntityIdentifier SrcEntityId => new EcEntityIdentifier(1, 1);
        public override EcEntityIdentifier TargetId => default;
        public override Pos2d TargetPos => default;
        public override int SkillSlot => 0;
        public override bool Interrupted => false;
        public override ECViewEntityData Entity => null;
        public override FightSkillComponentInfo Info => null;
    }
    sealed class Grid : ECGridTransformData
    {
        public bool Mirrored;
        public override Pos2d Pos => default;
        public override Direction Direction => default;
        public override bool FlipX => Mirrored;
        public override ECGridTransformInfo Info => null;
        public override Vector3 GridToPosition(Pos2d pos) => Vector3.zero;
        public override Pos2d PositionToGrid(Vector3 pos) => default;
        public override void AddPosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver value) { }
        public override void RemovePosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver value) { }
    }
    sealed class Hit : FightHitChainedComponent
    {
        public override EcEntityIdentifier SkillId => new EcEntityIdentifier(1, 4);
        public override ECViewEntityData Entity { get; } = new Data();
        public override FightHitGridTransformData GridTransform => null;
        public override FightHitBaseComponentInfo Info { get; } = new FightHitChainedComponentInfo { Offset = new Vector3(1, 2, 3) };
        public override Pos2d StartGridPos => new Pos2d(4, 5);
        public override List<HitScopCfg> GetScopes() => new List<HitScopCfg>();
    }
    sealed class Services : IFightHitViewServices
    {
        public MyEntity Skill, Source;
        public MyEntity GetEntity(EcEntityIdentifier id) => id.Equals(new EcEntityIdentifier(1, 4)) ? Skill : Source;
        public Vector3 GridToPos(Pos2d pos) => new Vector3(pos.X * 2, pos.Y * 3, 0);
        public Vector3 ToWorldPos(Vector3 pos) => pos + new Vector3(10, 20, 30);
    }
    sealed class Recorder : IMyPlayableManager
    {
        public int Calls;
        public GameObject Source, Target, Graph;
        public Dictionary<string, object> Params;
        public Transform PlayableSlot => null;
        public MyPlayable Play(GameObject prefab, GameObject source, GameObject target, float speed = 1,
            GameObject parentGo = null, Dictionary<string, object> param = null, IMyPlayableNeedStop needStopObj = null)
        { Calls++; Graph = prefab; Source = source; Target = target; Params = param; return null; }
        public void RemoveAllPlayable(bool release) { }
        public void SetObjectPool(GamePrefabTypeSetPools<MyPlayable, GameObjectPoolBase<MyPlayable>> pools) { }
        public void ForceReleaseObjectPool() { }
    }
    sealed class Bridge : IECViewBridge, IDisposable
    {
        public GameObject GameObject { get; set; }
        readonly CancellationTokenSource cancellation = new CancellationTokenSource();
        public IServiceProvider ServiceProvider => null;
        public CancellationToken DestroyCancellationToken => cancellation.Token;
        public IClientVisibilitySupporter ClientVisibilitySupporter => null;
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge => null;
        public T GetView<T>() where T : class, IECView => null;
        public long StartCoroutine(IEnumerator execution) => throw new Exception("Unexpected chained coroutine");
        public void StopCoroutine(long id) { }
        public void Dispose() { cancellation.Cancel(); cancellation.Dispose(); }
    }
    static void Field(object target, Type type, string name, object value) =>
        type.GetField(name, BindingFlags.NonPublic | BindingFlags.Instance).SetValue(target, value);
    static void Loaded(ECFightHitChainedView view) => typeof(ECFightHitChainedView).GetMethod("OnHitLoaded",
        BindingFlags.NonPublic | BindingFlags.Instance).Invoke(view, null);
    static void Begin()
    {
        SessionState.SetBool(Pending, false);
        var root = new GameObject("Current chained hit view boundary");
        try
        {
            var sourceObject = new GameObject("Source"); sourceObject.transform.SetParent(root.transform);
            var source = sourceObject.AddComponent<MyEntity>();
            var grid = new Grid(); sourceObject.AddComponent<MyGridTransform>().Component = grid;
            var skillObject = new GameObject("Skill"); skillObject.transform.SetParent(root.transform);
            var skill = skillObject.AddComponent<MyEntity>(); skill.Entity = new Data { Component = new Skill() };
            var hitObject = new GameObject("Hit"); hitObject.transform.SetParent(root.transform);
            var hit = hitObject.AddComponent<MyEntity>();
            hit.myContainer = root.AddComponent<CurrentChainedHitContainer>();
            var graph = new GameObject("Playable boundary"); graph.transform.SetParent(root.transform);
            var recorder = new Recorder(); var view = new ECFightHitChainedView {
                ViewServices = new Services { Skill = skill, Source = source }, MyPlayableManager = recorder };
            var bridge = new Bridge { GameObject = hitObject }; ((IECView)view).Init(bridge);
            Field(view, typeof(ECFightHitView), "mHitComponent", new Hit());
            Field(view, typeof(ECFightHitView), "mHitEntity", hit);
            Field(view, typeof(ECFightHitChainedView), "mHitToNextHitPlayable", graph);
            Loaded(view);
            if (recorder.Calls != 1 || recorder.Graph != graph || recorder.Target != hitObject
                || recorder.Source.transform.position != new Vector3(19, 37, 33)
                || recorder.Source.transform.parent != root.transform
                || recorder.Params.Count != 1 || recorder.Params["ChainedHitCharacterGo"] != sourceObject)
                throw new Exception("Current chain origin/target/offset parameters differ");
            var anchor = recorder.Source; grid.Mirrored = true; Loaded(view);
            if (recorder.Calls != 2 || recorder.Source != anchor || anchor.transform.position != new Vector3(17, 37, 33))
                throw new Exception("Current chain mirror or anchor reuse differs");
            var start = (Pos2d)typeof(ECFightHitChainedView).GetMethod("GetStartPos", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(view, null);
            if (start.X != 4 || start.Y != 5) throw new Exception("Current chain delay origin differs");
            var refs = new HashSet<GameObject>(); view.TryGetPlayables(ref refs);
            if (!refs.SetEquals(new[] { graph })) throw new Exception("Current chain references differ");
            Field(view, typeof(ECFightHitChainedView), "mHitToNextHitPlayable", null); Loaded(view);
            if (recorder.Calls != 2) throw new Exception("Null chained graph started playback");
            var playable = graph.AddComponent<MyPlayable>();
            var trailObject = new GameObject("Inactive trail boundary"); trailObject.transform.SetParent(graph.transform);
            var trail = trailObject.AddComponent<TrailRenderer>(); trail.emitting = false;
            trailObject.SetActive(false);
            graph.AddComponent<ApplyOnStopClearTrail>();
            trail.AddPositions(new[] { Vector3.zero, Vector3.one });
            playable.OnStop.SafeInvoke(playable);
            if (trail.positionCount != 0) throw new Exception("Current native stop did not clear an inactive trail");
            trail.AddPositions(new[] { Vector3.zero, Vector3.one });
            playable.OnFadeOut.SafeInvoke(playable, 1);
            if (trail.positionCount != 2) throw new Exception("Current trail clear changed fade ordering");
            var laterObject = new GameObject("Later trail boundary"); laterObject.transform.SetParent(graph.transform);
            var laterTrail = laterObject.AddComponent<TrailRenderer>(); laterTrail.emitting = false;
            laterTrail.AddPositions(new[] { Vector3.zero, Vector3.one });
            playable.OnStop.SafeInvoke(playable);
            if (trail.positionCount != 0 || laterTrail.positionCount != 2)
                throw new Exception("Current trail clear did not preserve its original cached traversal");
            bridge.Dispose();
            EditorApplication.delayCall += () => {
                try {
                    if (anchor) throw new Exception("Current chain release left its anchor alive");
                    File.WriteAllText(Path.GetFullPath(Path.Combine(Application.dataPath, "../../chained-hit-view-result.json")), "{\"passed\":true,\"checks\":9}");
                    EditorApplication.Exit(0);
                } catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
                finally { UnityEngine.Object.Destroy(root); }
            };
        }
        catch (Exception error) { Debug.LogException(error); UnityEngine.Object.Destroy(root); EditorApplication.Exit(1); }
    }
}
public sealed class CurrentChainedHitContainer : MyContainer
{
    public override IECViewMapRootLifetime Container => null;
    public override MyEntity MyRootEntity => null;
    public override ILogger Logger => Debug.unityLogger;
}
