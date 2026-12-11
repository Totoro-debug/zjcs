using System;
using System.Collections.Generic;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using static Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts;

namespace Zjcs.Offline.World.MapTracking
{
    // The original supporters keep their native Common types, reward formulas,
    // cost branches and count state. Only local notifications cross this ABI.
    public sealed class SharedMapAutoRules
    {
        static Assembly assembly;
        static string digest;
        readonly object context;
        public SharedMapAutoRules(object player, int map, ITrackingPanelPlayer localPlayer)
        {
            // The desktop map can enter without the original application boot.
            // Keep an existing shared handler; initialize its original default only once.
            var common = player.GetType().Assembly;
            var utils = common.GetType("Common.GameUtils", true);
            if (utils.GetField("sInstance", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null) == null)
                utils.GetMethod("Init").Invoke(null, new[] { Activator.CreateInstance(common.GetType("Common.GameUtilsHandler", true)) });
            var payload = Resources.Load<TextAsset>("MapTracking/auto-rules");
            var proof = Resources.Load<TextAsset>("MapTracking/auto-rules-hash");
            if (!payload || !proof) throw new InvalidOperationException("Current original auto-interaction rules are missing.");
            var record = JObject.Parse(proof.text);
            if (string.IsNullOrEmpty((string)record["Manifest"])) throw new InvalidOperationException("Current original rules are required.");
            string expected = (string)record["Sha256"]; NativeMap14SharedAssemblies.Verify(payload.bytes, expected);
            if (assembly != null && digest != expected) throw new InvalidOperationException("Another auto-interaction rule version is loaded.");
            if (assembly == null) { assembly = Assembly.Load(payload.bytes); digest = expected; }
            var type = assembly.GetType("Zjcs.Native.MapAutoInteraction.NativeAutoContext", true);
            context = Activator.CreateInstance(type, player, map);
            type.GetField("TaskProgressSource").SetValue(context, (Func<long,long[]>)(id => {
                var task = localPlayer.GetTaskData(id) ?? throw new InvalidOperationException("Original hosting task no longer exists: " + id);
                var progress = task.GetProgress(); return new[] { progress.current, progress.target };
            }));
            type.GetField("SubscribeItem").SetValue(context, (Func<Action<int,long,long>, IDisposable>)(callback => {
                Action<TrackingPlayerItem,long,object> listener = (item, before, _) => callback(item.Id, before, localPlayer.GetItemAmount(item.Id));
                localPlayer.OnItemCountUpdate += listener;
                return new Subscription(() => localPlayer.OnItemCountUpdate -= listener);
            }));
            type.GetField("SubscribeTask").SetValue(context, (Func<Action<long>, IDisposable>)(callback => {
                Action<ITrackingTask> listener = task => callback(task.TaskId);
                localPlayer.OnTaskUpdate += listener;
                return new Subscription(() => localPlayer.OnTaskUpdate -= listener);
            }));
        }
        public IAutoTouchSupporter CreateTouch(TrackingAutoTouchRequest request) => new Touch(Call(context, "CreateTouch",
            request.EntityClasses, request.RequireCount, request.ItemId, request.Area, request.MonsterDrop));
        public SharedMapTransferRules CreateTransfer(object player, object character, Func<object[]> entities, Func<int, object> placement)
            => new SharedMapTransferRules(Activator.CreateInstance(assembly.GetType("Zjcs.Native.MapAutoInteraction.NativeTransferContext", true),
                player, character, entities, placement));
        public void SynchronizeInventory(Dictionary<int,long> items) => Call(context,"SynchronizeInventory",items);
        public void SynchronizeLevel(int level,int subRank) => Call(context,"SynchronizeLevel",level,subRank);
        public IAutoKillSupporter CreateKill(TrackingAutoKillRequest request) => new Kill(Call(context, "CreateKill",
            request.EntityClasses, request.TaskId, request.RequireCount, request.MonsterId, request.Area));
        public bool CheckCosts(TrackingWorldEntity entity) => (bool)Call(context, "CheckCosts", entity.Native);
        public int TiliId => (int)Get(context, "TiliId");
        public int InteractionItem(int entityClass) => (int)Call(context, "InteractionItem", entityClass);
        public List<int> MaxPublicAreas(int item) => (List<int>)Call(context, "MaxPublicAreas", item);
        public int EvaluateStageMainMonster(TrackingWorldEntity entity) => (int)Call(context, "EvaluateStageMainMonster", entity.Native);
        public Dictionary<int, long> Costs(TrackingWorldEntity entity) => (Dictionary<int, long>)Call(context, "Costs", entity.Native);
        public bool FunctionDisabled(int entityClass) => (bool)Call(context, "FunctionDisabled", entityClass);
        public bool IsActivityRefresh(TrackingWorldEntity entity) => (bool)Call(context, "IsActivityRefresh", entity.Native);
        public float InteractionDuration(TrackingWorldEntity entity, int entityClass)
        {
            object stage = entity.Native.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(entity.Native, new object[] { entity.Native.GetType().Assembly.GetType("Common.WorldStageComponent", true) });
            return (float)Call(context, "InteractionDuration", stage, entityClass);
        }
        sealed class Subscription : IDisposable
        {
            Action dispose;
            public Subscription(Action dispose) => this.dispose = dispose;
            public void Dispose() { dispose?.Invoke(); dispose = null; }
        }
        abstract class Supporter : IAutoInteractionSupporter
        {
            protected readonly object Native;
            protected Supporter(object native) => Native = native;
            public HashSet<int> TargetEntityClassIds => (HashSet<int>)Get(Native, nameof(TargetEntityClassIds));
            public long TiliCost => (long)Get(Native, nameof(TiliCost));
            public int PriorityArea => (int)Get(Native, nameof(PriorityArea));
            public int HostingTouchTimes => (int)Get(Native, nameof(HostingTouchTimes));
            public bool IsHostingByTimes => (bool)Get(Native, nameof(IsHostingByTimes));
            public int RemainingTouchTimes => (int)Get(Native, nameof(RemainingTouchTimes));
            public event Action OnProgressUpdated
            {
                add => Native.GetType().GetEvent(nameof(OnProgressUpdated)).AddEventHandler(Native, value);
                remove => Native.GetType().GetEvent(nameof(OnProgressUpdated)).RemoveEventHandler(Native, value);
            }
            public bool CheckIsAutoInteractionTarget(TrackingWorldEntity entity) => (bool)Call(Native, nameof(CheckIsAutoInteractionTarget), entity.Native);
            public bool CheckAutoStop() => (bool)Call(Native, nameof(CheckAutoStop));
            public void Init() => Call(Native, nameof(Init));
            public int GetRemainTouchTimes() => (int)Call(Native, nameof(GetRemainTouchTimes));
            public void SetHostingTouchTimes(int times) => Call(Native, nameof(SetHostingTouchTimes), times);
            public long GetTiliCost(int times) => (long)Call(Native, nameof(GetTiliCost), times);
            public long GetEstimateAward(int times) => (long)Call(Native, nameof(GetEstimateAward), times);
            public void TouchTimesSuccess() => Call(Native, nameof(TouchTimesSuccess));
            public long GetRemainCount() => (long)Call(Native, nameof(GetRemainCount));
            public void Release() => Call(Native, nameof(Release));
        }
        sealed class Touch : Supporter, IAutoTouchSupporter
        { public Touch(object native) : base(native) { } public int ItemId => (int)Get(Native, nameof(ItemId)); }
        sealed class Kill : Supporter, IAutoKillSupporter
        {
            public Kill(object native) : base(native) { }
            public long TaskId => (long)Get(Native, nameof(TaskId));
            public string GetIconPath() => (string)Call(Native, nameof(GetIconPath));
        }
    }
    public sealed class SharedMapTransferRules : IDisposable
    {
        readonly object context;
        internal SharedMapTransferRules(object context) => this.context = context;
        public int[][] Arrivals() => (int[][])Call(context, "Arrivals");
        public object At(int x, int y) => Call(context, "At", x, y);
        public int[][] Choose(int x, int y, int[][] walk, int[][] transfer, object target)
            => (int[][])Call(context, "Choose", x, y, walk, transfer, target);
        public void Added(TrackingWorldEntity entity) => Call(context, "Added", entity.Native);
        public void Removed(TrackingWorldEntity entity) => Removed(entity.Id);
        public void Removed(Zjcs.Official.StoryPlayables.EcEntityIdentifier id) => Call(context, "Removed", id.ContainerId,id.EntityId);
        public void Dispose() => Call(context, "Dispose");
    }
}
