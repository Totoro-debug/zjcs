using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using Cysharp.Threading.Tasks;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityStoryOperations;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.StoryPlayables;
using Zjcs.Offline.State;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.EntityStoryOperations;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14ClientEntities;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;
using Pos2d = Zjcs.Official.World.NativeTerrain.Common.Pos2d;

[InitializeOnLoad]
public static class EntityStoryOperationsValidation
{
    const string Key = "Zjcs.EntityStoryOperationsValidation";
    static EntityStoryOperationsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Entity story operations validation").AddComponent<EntityStoryOperationsRunner>();
        };
        EditorApplication.update += () => { if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", float.MaxValue)) Finish(new TimeoutException()); };
    }
    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true); SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error == null) Debug.Log("CURRENT_ENTITY_STORY_OPERATIONS_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}
public sealed class EntityStoryOperationsRunner : MonoBehaviour
{
    int errors;
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    void Log(string value, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    void OnDestroy() { Application.logMessageReceived -= Log; }
    IEnumerator Start()
    {
        Application.runInBackground = true; AudioListener.volume = 0; Application.logMessageReceived += Log;
        var stack = new Stack<IEnumerator>(); stack.Push(Steps());
        while (stack.Count > 0)
        {
            object current;
            try { var top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; } current = top.Current; if (current is IEnumerator nested && !(current is CustomYieldInstruction)) { stack.Push(nested); continue; } }
            catch (Exception error) { EntityStoryOperationsValidation.Finish(error); yield break; }
            yield return current;
        }
        EntityStoryOperationsValidation.Finish(errors == 0 ? null : new Exception("Unexpected errors: " + errors));
    }
    IEnumerator Steps()
    {
        using var world = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
        var load = world.LoadClient(_ => 1, 21); while (load.MoveNext()) yield return load.Current;
        var save = new OfflineMainlineSave(); save.Player.CharacterCreated = true; save.Player.CharacterName = "Isolated story NPC";
        save.Player.Level = 1; save.Player.SubRank = 1; save.Player.InitialWeaponType = 201;
        save.Player.Wardrobe.Sex = 1; save.Player.Wardrobe.Profession = 1;
        save.Player.ProfessionLevels.Add(new OfflineProfessionLevel { Profession = 1, Level = 1 });
        var raw = ((IDictionary)NativeMap14SharedPrefabs.Get(world.Data.Placement, "MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(r => r, _ => 0);
        save.World.Maps.Add(new OfflineMapProgress { MapClassId = 10, Regions = raw.Keys.Select(r => new OfflineRegionProgress { Region = r }).ToList() });
        var player = MainlineSharedPlayerProjection.Create(world, save, 731, _ => raw); world.StartClient(player, 23, 22);
        var context = new NativeEntityStoryContext(world, player);
        using var state = new NativeMap14ClientEntityState(world.Assemblies, world.Root, world.Data, world.Configuration, 731, () => false);
        var npc = state.Instantiate(state.GetCommonPrefab(8402)); state.SetContainer(npc, state); state.SetIdentifier(npc, new EcEntityIdentifier(-1, -1));
        state.Grid(npc).Pos = new Pos2d(23, 23); state.Awake(npc); var native = (NativeMap14SharedViewEntity)npc;
        context.BindExtraData(native); context.BindExtraData(native);
        Debug.Log("Actual original client NPC identity: logic=" + context.ResolveLogicEntityId(npc.Id) + ", tag=" + (context.GetEntityTag(npc) ?? "<null>"));
        Require(context.ResolveLogicEntityId(npc.Id) == -1 && context.GetEntityTag(npc) == "", "Original client-only NPC logic/tag values");
        var source = JObject.Parse(Resources.Load<TextAsset>("EntityStoryValidation/npc8402-provider").text);
        var provider = new ECWorldStageCfgConditionProvider();
        var configs = new List<ECWorldStageCfgConditionProvider.ConditionStateCfgs>();
        foreach (var row in source["mConditionStateCfgsList"])
            configs.Add(new ECWorldStageCfgConditionProvider.ConditionStateCfgs { Configs = row["Configs"].Select((c, index) =>
                new ECWorldStageCfgConditionProvider.ConditionStateCfg { MapEntityBehMatchId = (int)c["MapEntityBehMatchId"], StageStateCfg = new WorldStageStateCfg { myUIName = "Actual config " + index } }).ToArray() });
        typeof(ECWorldStageCfgConditionProvider).GetField("mConditionStateCfgsList", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(provider, configs);
        var host = new Host(context, gameObject, npc);
        var actualCfg = provider.GetStageStateCfg(host, native.Stage);
        Require(ReferenceEquals(actualCfg, configs[0].Configs.First(c => c.MapEntityBehMatchId <= 0).StageStateCfg), "Actual original NPC provider selects its authored fallback");
        foreach (var match in configs.SelectMany(c => c.Configs).Where(c => c.MapEntityBehMatchId > 0))
        {
            var behavior = context.Get(match.MapEntityBehMatchId); Require(behavior != null, "Current behavior table row");
            if (behavior.ConditionId >= 0)
            {
                var condition = context.GetCondition(behavior.ConditionId); Require(condition != null, "Current condition table row");
                Debug.Log("Actual original NPC condition result: " + behavior.ConditionId + "=" + condition.IsMet(player));
            }
        }
        var hub = context.CreateDataHub(); hub.SupplyMapClassId(10);
        Require(!context.GetCondition(1201).IsMet(player), "Original region progress condition reads the same fresh player");
        var keyType = world.Assemblies.CommonType("ConditionDataType");
        var args = new[] { Enum.Parse(keyType, "PlayerMapClassId"), (object)0L };
        Require((bool)hub.Original.GetType().GetMethod("TryGetData", new[] { keyType, typeof(long).MakeByRefType() }).Invoke(hub.Original, args) && (long)args[1] == 10,
            "Actual original data hub receives the map id as its numeric value");
        var extraType = world.Assemblies.CommonType("EntityExtraDataType");
        var extra = native.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(native.Original, new[] { world.Assemblies.CommonType("EntityExtraDataComponent") });
        extra.GetType().GetMethod("AddIntData").Invoke(extra, new[] { Enum.Parse(extraType, "ShopLevelGroupId"), (object)37 });
        Require(npc.GetComponent<IEntityStoryExtraData>().TryGetShopLevelGroupId(out int shop) && shop == 37, "Actual original entity shop parameter");
        var operation = new ECWorldStageInteractionOperationOnlyStory(); var end = new End();
        operation.StoryEndOperation = new ECWorldStageInteractionOperationItemData { InteractionOperation = end };
        Require(!operation.DoOper(host, null), "Null stage preserves original rejection");
        Require(operation.DoOper(host, native.Stage) && host.Plays == 1 && host.Hooks == 1, "Story starts once with a click hook");
        Require(host.Parameter is StoryNationShopParam param && param.ShopId == 37 && host.Token.CanBeCanceled, "Original extra-data parameter and cancellation reach playback");
        Require(operation.DoOper(host, native.Stage) && host.Plays == 1 && host.Hooks == 1, "Repeated interaction does not replay a running story");
        host.Initialize(); Require(host.Hooks == 0 && host.Focus.Sets == 1 && host.Fallbacks == 1, "Story initialization releases the hook before focusing the actual actor");
        host.Complete(); yield return null;
        Require(host.Focus.Removes == 1 && end.Calls == 1 && ReferenceEquals(end.Stage, native.Stage), "Original story end clears focus before the following operation");
        operation.DoOper(host, native.Stage); Require(host.Plays == 2 && host.Hooks == 1, "Completed story can run again");
        var token = host.Token; operation.Release(); Require(token.IsCancellationRequested && host.Hooks == 0 && end.Releases == 1, "Release cancels the pending story and releases owned hooks and following operations");
        host.Complete(); yield return null;
        Require(end.Calls == 2, "Original completion continuation is retained after release");
        provider.Release(); host.Dispose(); yield return null;
        Debug.Log("Verified current NPC configuration, original map/tag/parser/data-hub/extra-data queries and native story operation hook/focus/reentry/release ordering.");
    }
    sealed class End : ECWorldStageInteractionOperationBase
    {
        public int Calls, Releases; public ECWorldStageStateData Stage;
        public override bool DoOper(IServiceProvider provider, ECWorldStageStateData stage) { Calls++; Stage = stage; return true; }
        public override bool ExistOperation<T>() => OperationIsThis<T>(); public override void Release() { Releases++; }
    }
    sealed class Focus : IEntityStoryFocus { public int Sets, Removes; public void SetEntityFocusPlayer() { Sets++; } public void RemoveEntityFocusPlayer() { Removes++; } }
    sealed class Host : IServiceProvider, IEntityStoryMapRoot, IEntityStoryPerformance, IEntityStoryPlayback, IDisposable
    {
        readonly NativeEntityStoryContext context; readonly GameObject root; readonly MyEntity actor;
        public readonly Focus Focus = new Focus(); public ClientContainer MyContainer { get; }
        public int CurrentMapClassId => context.CurrentMapClassId; public int Hooks, Plays, Fallbacks;
        public Action Initialize; public CancellationToken Token; public IStoryInputParams Parameter;
        UniTaskCompletionSource completion;
        public Host(NativeEntityStoryContext context, GameObject root, ECViewEntityData entity)
        {
            this.context = context; this.root = new GameObject("Original story container boundary");
            MyContainer = this.root.AddComponent<ClientContainer>(); MyContainer.myEntitySlot = this.root.transform; MyContainer.MyContainerHandler = new Registry();
            actor = new GameObject("Actual shared story NPC").AddComponent<MyEntity>(); actor.transform.SetParent(this.root.transform); actor.Bind(MyContainer, entity, true);
        }
        public object GetService(Type type) => type == typeof(IEntityMapConditionContext) ? context : type.IsInstanceOfType(this) ? this : throw new NotSupportedException(type.FullName);
        public IEntityStoryDataHub CreateDataHub() => context.CreateDataHub();
        public IDisposable SubscribeHookMapInput(EcEntityIdentifier id) { Hooks++; return new Lease(() => Hooks--); }
        public MyEntity FindMyEntityByEcEntity(ECViewEntityData entity) { Fallbacks++; Require(ReferenceEquals(entity, actor.Entity), "Original performance lookup identity"); return actor; }
        public IEntityStoryFocus GetFocusView(MyEntity entity) { Require(entity == actor, "Original actor focus lookup"); return Focus; }
        public UniTask Play(ECViewEntityData entity, MapTalkScenario scenario, IEntityStoryDataHub dataHub, Action initialize, IServiceProvider provider, CancellationToken token, IStoryInputParams storyParam, IDialogInitiator initiator)
        { Plays++; Initialize = initialize; Token = token; Parameter = storyParam; completion = new UniTaskCompletionSource(); return completion.Task; }
        public void Complete() => completion.TrySetResult(); public void Dispose() { UnityEngine.Object.Destroy(root); }
    }
    sealed class Registry : IMyContainerHandler
    {
        public ClientContainer MyContainer => null; public IClientEntityContainer Container => null; public EntityGridGroundData GridGround => null;
        public MyEntity MyRootEntity => null; public ECViewEntityData RootEntity => null;
        public void RegisterContainer(ClientContainer value, IClientEntityContainer source) { } public void UnregisterContainer() { }
    }
    sealed class Lease : IDisposable { Action release; public Lease(Action value) { release = value; } public void Dispose() { var value = release; release = null; value?.Invoke(); } }
}
