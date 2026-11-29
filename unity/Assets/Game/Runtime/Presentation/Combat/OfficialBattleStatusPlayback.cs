using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Official.BattleGridItemEntities;
using Zjcs.Official.BattleStatusPlayables;
using Zjcs.Official.EntityActions;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;

namespace Zjcs.Presentation.Combat
{
    /// <summary>Plays complete original character-status entities at their captured transition times.</summary>
    public sealed class OfficialBattleStatusPlayback : IMyActionEntityLookup, IServiceProvider, IECViewInjection, IDisposable
    {
        public sealed class CatalogReplacement
        {
            internal readonly string Previous, Incoming;
            internal readonly int[] StatusIds;

            public CatalogReplacement(string previous, string incoming, params int[] statusIds)
            {
                if (string.IsNullOrEmpty(previous) || string.IsNullOrEmpty(incoming) || previous == incoming
                    || statusIds == null || statusIds.Length == 0)
                    throw new ArgumentException("A status migration must declare its source catalogs and entity IDs.");
                Previous = previous; Incoming = incoming; StatusIds = (int[])statusIds.Clone();
                foreach (int id in StatusIds)
                    if (id <= 0) throw new ArgumentOutOfRangeException(nameof(statusIds));
            }
        }

        [Serializable] private sealed class Catalog { public Entry[] graphs; }
        [Serializable] private sealed class Entry { public int id; public string resource; }
        private sealed class Scheduled { public FightBattleStatusViewEvent Event; public float Remaining; }
        private sealed class State : BattleStatusRoundStartViewData, IFightStatusPlayableState
        {
            public FightBattleStatusViewState Value;
            public ShieldData Shield;
            public AbsoluteData Absolute;
            public int StackedCount => Value.StackCount;
            public bool CanStackCount => Value.CanStack;
            public bool Forbidden => Value.Forbidden;
            public override int GetRemainCount() => Value.RoundStartRemainingCount;
            public event Action<IFightStatusPlayableState, int, int> OnStatusStackUpdate;
            public event Action<IFightStatusPlayableState> OnInvoked;
            public event Action<IFightStatusPlayableState, bool> OnForbiddenChanged;
            public void Update(FightBattleStatusViewState value)
            {
                var previous = Value; Value = value;
                if (previous.StackCount != value.StackCount || previous.SharedStackCount != value.SharedStackCount)
                    OnStatusStackUpdate?.Invoke(this, previous.StackCount, value.StackCount);
                if (previous.Forbidden != value.Forbidden) OnForbiddenChanged?.Invoke(this, previous.Forbidden);
                if (previous.RoundStartRemainingCount != value.RoundStartRemainingCount) NotifyRemainCountUpdate();
                if (previous.ShieldMaximum != value.ShieldMaximum || previous.ShieldRemaining != value.ShieldRemaining)
                    Shield?.NotifyRemainData(new EcEntityIdentifier(4, value.InstanceId), value.ShieldMaximum, value.ShieldRemaining);
                if (previous.AbsoluteTriggerCount != value.AbsoluteTriggerCount)
                    Absolute?.NotifyTriggerCount(value.AbsoluteTriggerCount);
            }
            public void Invoke() => OnInvoked?.Invoke(this);
            public void SharedStackChanged() => OnStatusStackUpdate?.Invoke(this, Value.StackCount, Value.StackCount);
        }
        private sealed class Context : IFightStatusPlayableContext, ICurrentFightStatusPlayableContext, IMyActionEntityLookup
        {
            public State Status;
            public int OwnerId;
            public MyEntity OwnerEntity;
            public GameObject Owner { get; set; }
            public GameObject Creator { get; set; }
            public GameObject Master { get; set; }
            public MyFightStatusAgent Agent { get; set; }
            public bool HasIcon { get; set; }
            public IFightStatusPlayableState State => Status;
            public ICurrentFightStatusPlayableView CurrentPlayableView { get; set; }
            public int? ShareId => Status.Value.ShareId > 0 ? (int?)Status.Value.ShareId : null;
            // Removal belongs to this model, even if the scene already replaced it.
            public MyEntity GetEntity(EcEntityIdentifier id)
                => id.Equals(new EcEntityIdentifier(1, OwnerId)) ? OwnerEntity : null;
        }
        private sealed class ActionData : ActionComponentData
        {
            public int Owner;
            public override EcEntityIdentifier ApplyId => new EcEntityIdentifier(1, Owner);
            public override object ComponentInfo => null;
        }
        private sealed class ShieldData : BattleStatusShieldViewData
        {
            public GameObject Owner;
            public override GameObject ApplyObject => Owner;
        }
        private sealed class AbsoluteData : BattleStatusDamageReduceAbsoluteViewData
        {
            public GameObject Owner;
            public State Status;
            public override GameObject ApplyObject => Owner;
            public override int MaximumCount => Status.Value.AbsoluteMaximumCount;
        }
        private sealed class EntityData : ECViewEntityData, IBattleGridComponentViewData
        {
            public State Status;
            public ActionData Action;
            public override int ClassId => Status.Value.ClassId;
            public override EcEntityIdentifier Id => new EcEntityIdentifier(4, Status.Value.InstanceId);
            public override T GetComponent<T>()
            {
                object result = typeof(T) == typeof(IBattleGridComponentViewData) ? this
                    : typeof(T) == typeof(ActionComponentData) ? Action
                    : typeof(T) == typeof(BattleStatusShieldViewData) ? Status.Shield
                    : typeof(T) == typeof(BattleStatusDamageReduceAbsoluteViewData) ? Status.Absolute
                    : typeof(T) == typeof(IFightStatusPlayableState) ? Status
                    : typeof(T) == typeof(BattleStatusRoundStartViewData) && Status.Value.HasRoundStart ? Status : null;
                return result == null ? default : (T)result;
            }
        }
        private sealed class Lease
        {
            public MyEntity Entity;
            public MyFightStatus View;
            public State State;
            public Context Context;
        }
        private sealed class Deferred
        { public int Owner; public FightBattleStatusViewState Status; public bool Fresh; }

        private FightBattleExecutor executor;
        private FightBattleCheckpoint checkpoint;
        private Func<int, FightBattleUnitState> liveUnit;
        private readonly OfflineBattleNativePlayableScope scope;
        private readonly Func<int, Transform> body;
        private readonly Func<int, bool> hasIcon;
        private readonly Transform root;
        private readonly GameObject staging;
        private readonly OfficialBattleEntityPositionContainer container;
        private readonly Dictionary<int, GameObject> prefabs = new Dictionary<int, GameObject>();
        private readonly Dictionary<long, Lease> leases = new Dictionary<long, Lease>();
        private readonly Dictionary<long, Deferred> deferred = new Dictionary<long, Deferred>();
        private readonly List<MyFightStatusAgent> ownedAgents = new List<MyFightStatusAgent>();
        private readonly List<Scheduled> pending = new List<Scheduled>();
        private bool disposed;

        public OfficialBattleStatusPlayback(FightBattleExecutor executor, Transform root,
            OfflineBattleNativePlayableScope scope, Func<int, Transform> body, Func<int, bool> hasIcon,
            params string[] catalogs)
            : this(executor, root, scope, body, hasIcon, Array.Empty<CatalogReplacement>(), catalogs) { }

        public OfficialBattleStatusPlayback(FightBattleExecutor executor, Transform root,
            OfflineBattleNativePlayableScope scope, Func<int, Transform> body, Func<int, bool> hasIcon,
            IReadOnlyList<CatalogReplacement> replacements, params string[] catalogs)
            : this(executor?.State ?? throw new ArgumentNullException(nameof(executor)), root, scope, body, hasIcon, replacements, catalogs)
        {
            this.executor = executor;
        }

        public OfficialBattleStatusPlayback(FightBattleCheckpoint checkpoint, Transform root,
            OfflineBattleNativePlayableScope scope, Func<int, Transform> body, Func<int, bool> hasIcon,
            params string[] catalogs)
            : this(checkpoint, root, scope, body, hasIcon, Array.Empty<CatalogReplacement>(), catalogs) { }

        private OfficialBattleStatusPlayback(FightBattleCheckpoint checkpoint, Transform root,
            OfflineBattleNativePlayableScope scope, Func<int, Transform> body, Func<int, bool> hasIcon,
            IReadOnlyList<CatalogReplacement> replacements, params string[] catalogs)
        {
            this.checkpoint = checkpoint ?? throw new ArgumentNullException(nameof(checkpoint));
            this.root = root ?? throw new ArgumentNullException(nameof(root));
            this.scope = scope ?? throw new ArgumentNullException(nameof(scope));
            this.body = body ?? throw new ArgumentNullException(nameof(body));
            this.hasIcon = hasIcon ?? throw new ArgumentNullException(nameof(hasIcon));
            var declarations = new Dictionary<int, CatalogReplacement>();
            foreach (var replacement in replacements ?? throw new ArgumentNullException(nameof(replacements)))
                foreach (int id in replacement.StatusIds) declarations.Add(id, replacement);
            var owners = new Dictionary<int, string>();
            foreach (string path in catalogs)
            {
                var text = Resources.Load<TextAsset>(path);
                if (!text) throw new InvalidOperationException("Original status prefab catalog is missing: " + path);
                foreach (var entry in JsonUtility.FromJson<Catalog>(text.text).graphs)
                {
                    var prefab = Resources.Load<GameObject>(entry.resource);
                    if (!prefab || !prefab.GetComponent<MyEntity>() || !prefab.GetComponent<MyFightStatus>())
                        throw new InvalidOperationException("Original status prefab is unbound: " + entry.id);
                    if (owners.TryGetValue(entry.id, out string previous))
                    {
                        if (!declarations.TryGetValue(entry.id, out var replacement)
                            || previous != replacement.Previous || path != replacement.Incoming)
                            throw new InvalidOperationException("Undeclared original status prefab replacement: "
                                + entry.id + " (" + previous + " -> " + path + ")");
                        prefabs[entry.id] = prefab;
                    }
                    else prefabs.Add(entry.id, prefab);
                    owners[entry.id] = path;
                }
            }
            staging = new GameObject("Inactive original character-status staging");
            staging.transform.SetParent(root, false); staging.SetActive(false);
            container = staging.AddComponent<OfficialBattleEntityPositionContainer>(); container.EntitySlot = root;
        }

        public int Count => leases.Count;
        public float NextDelay => pending.Count == 0 ? float.PositiveInfinity : pending[0].Remaining;
        private static long Key(int owner, int instance) => ((long)owner << 32) | (uint)instance;

        internal void Rebind(FightBattleExecutor next)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleStatusPlayback));
            executor = next ?? throw new ArgumentNullException(nameof(next));
            checkpoint = executor.State;
        }

        public void Restore(FightBattleCheckpoint state = null)
        {
            checkpoint = state ?? executor?.State ?? checkpoint;
            pending.Clear(); deferred.Clear();
            foreach (long key in new List<long>(leases.Keys)) End(key);
            foreach (var owner in checkpoint.Units)
                foreach (var status in owner.Statuses)
                    if (owner.CharacterType != 6 && status.Components?.Seconds?.DefinitionResolved != true
                        && prefabs.ContainsKey(status.ClassId))
                        Start(owner.Id, FightBattleStatusViewState.Capture(status, owner), false);
        }

        public void Enqueue(FightBattleStepEvent step)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleStatusPlayback));
            if (step?.StatusViewEvents == null) return;
            foreach (var value in step.StatusViewEvents)
            {
                if (value?.Status == null || !prefabs.ContainsKey(value.Status.ClassId)) continue;
                var scheduled = new Scheduled { Event = value, Remaining = Mathf.Max(0f, value.Delay) };
                // Nested hit and round offsets can overlap. Keep transitions of the
                // same status in settlement order, including a reused instance ID.
                for (int i = pending.Count - 1; i >= 0 && pending[i].Remaining > scheduled.Remaining; i--)
                {
                    var earlier = pending[i];
                    if (earlier.Event.OwnerId != value.OwnerId
                        || earlier.Event.Status.InstanceId != value.Status.InstanceId) continue;
                    scheduled.Remaining = earlier.Remaining;
                    break;
                }
                int index = pending.FindIndex(other => other.Remaining > scheduled.Remaining);
                if (index < 0) pending.Add(scheduled); else pending.Insert(index, scheduled);
            }
        }

        /// <summary>Apply a transition captured while its live rule step is held.</summary>
        public void ApplyRecordedStatus(FightBattleStatusViewEvent value) => ApplyLiveStatus(value);

        internal void ApplyLiveStatus(FightBattleStatusViewEvent value)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleStatusPlayback));
            if (value?.Status == null) throw new ArgumentNullException(nameof(value));
            if (!prefabs.ContainsKey(value.Status.ClassId)) return;
            DispatchDue();
            pending.Insert(0, new Scheduled { Event = value, Remaining = 0f });
            DispatchDue();
        }

        public void AdvanceTimers(float elapsed) { foreach (var value in pending) value.Remaining -= elapsed; }

        public void DispatchDue()
        {
            SynchronizeBodies();
            foreach (var value in new List<Deferred>(deferred.Values)) Start(value.Owner, value.Status, value.Fresh);
            while (pending.Count > 0 && pending[0].Remaining <= 0f)
            {
                var value = pending[0].Event; pending.RemoveAt(0);
                long key = Key(value.OwnerId, value.Status.InstanceId);
                switch (value.Kind)
                {
                    case FightBattleStatusViewEventKind.Start: Start(value.OwnerId, value.Status, true); break;
                    case FightBattleStatusViewEventKind.Update:
                        if (leases.TryGetValue(key, out var lease))
                        {
                            lease.Context.Creator = Body(value.Status.CreatorId);
                            SupplySharedStack(lease.Context.Agent, value.Status);
                            scope.Dispatch(() => lease.State.Update(value.Status));
                        }
                        else if (deferred.TryGetValue(key, out var waiting)) waiting.Status = value.Status;
                        break;
                    case FightBattleStatusViewEventKind.Invoke:
                        if (leases.TryGetValue(key, out var invoked)) scope.Dispatch(invoked.State.Invoke);
                        break;
                    case FightBattleStatusViewEventKind.End:
                        if (leases.TryGetValue(key, out var ending)) SupplySharedStack(ending.Context.Agent, value.Status);
                        End(key);
                        foreach (var remaining in leases.Values)
                            if (remaining.Context.OwnerId == value.OwnerId && value.Status.ShareId > 0
                                && remaining.State.Value.ShareId == value.Status.ShareId)
                                scope.Dispatch(remaining.State.SharedStackChanged);
                        break;
                    default: throw new ArgumentOutOfRangeException(nameof(value.Kind));
                }
            }
        }

        private void SynchronizeBodies()
        {
            foreach (long key in new List<long>(leases.Keys))
            {
                var lease = leases[key];
                int owner = lease.Context.OwnerId;
                var target = Body(owner);
                if (lease.Context.Owner && lease.Context.Owner == target) continue;
                var status = lease.State.Value;
                End(key);
                // The state still exists. Restore its current view when its model
                // is ready, without replaying already elapsed state transitions.
                deferred[key] = new Deferred { Owner = owner, Status = status, Fresh = false };
            }
            ownedAgents.RemoveAll(agent => !agent);
        }

        private GameObject Body(int id) { var target = body(id); return target ? target.gameObject : null; }
        MyEntity IMyActionEntityLookup.GetEntity(EcEntityIdentifier id)
        {
            var target = Body(id.EntityId);
            return target ? target.GetComponent<MyEntity>() : null;
        }
        internal void BindLiveUnits(Func<int, FightBattleUnitState> lookup) => liveUnit = lookup;
        private int MasterId(int owner)
        {
            var live = liveUnit?.Invoke(owner);
            if (live != null) return live.MasterId;
            foreach (var unit in checkpoint.Units) if (unit.Id == owner) return unit.MasterId;
            return 0;
        }

        private void Start(int owner, FightBattleStatusViewState snapshot, bool fresh)
        {
            long key = Key(owner, snapshot.InstanceId);
            if (leases.ContainsKey(key)) throw new InvalidOperationException("Original status view started twice.");
            var target = Body(owner);
            if (!target) { deferred[key] = new Deferred { Owner = owner, Status = snapshot, Fresh = fresh }; return; }
            deferred.Remove(key);
            var agent = target.GetComponent<MyFightStatusAgent>();
            if (!agent) { agent = target.AddComponent<MyFightStatusAgent>(); ownedAgents.Add(agent); }
            SupplySharedStack(agent, snapshot);
            var go = UnityEngine.Object.Instantiate(prefabs[snapshot.ClassId], staging.transform, false);
            var entity = go.GetComponent<MyEntity>(); var view = go.GetComponent<MyFightStatus>();
            OfficialBattleCurrentViewBinding.Prepare(go, this);
            var state = new State { Value = snapshot };
            state.Shield = new ShieldData { Owner = target };
            state.Absolute = new AbsoluteData { Owner = target, Status = state };
            var context = new Context { Status = state, Owner = target, OwnerId = owner,
                OwnerEntity = target.GetComponent<MyEntity>(), Creator = Body(snapshot.CreatorId),
                Master = Body(MasterId(owner)), Agent = agent, HasIcon = hasIcon(snapshot.ClassId),
                CurrentPlayableView = CurrentStatusViewLookup.Get(view) };
            view.Bind(context, scope);
            foreach (var action in go.GetComponents<MyAction>())
            {
                if ((action.myEffect || action.myEndEffect || action.LoopEffectPlayable)
                    && !context.OwnerEntity)
                    throw new InvalidOperationException("Original status action owner entity is unbound: " + snapshot.ClassId);
                action.EntityLookup = context;
                action.mMyPlayableManager = scope;
                action.mMyPlayableCenter = scope.PlayableCenter;
            }
            foreach (var shield in go.GetComponents<MyFightStatusShieldPersistent>()) shield.mMyPlayableManager = scope;
            foreach (var absolute in go.GetComponents<MyFightStatusDamageReduceAbsolute>()) absolute.mMyPlayableManager = scope;
            foreach (var roundEnd in go.GetComponents<MyFightStatusRoundEnd>()) roundEnd.mMyPlayableManager = scope;
            entity.Bind(container, new EntityData { Status = state, Action = new ActionData { Owner = owner } }, fresh);
            leases.Add(key, new Lease { Entity = entity, View = view, State = state, Context = context });
            go.transform.SetParent(root, false);
            // MyFightStatus was originally a MyComponent before the counter component
            // in this prefab. Its adapted MonoBehaviour still starts in that order.
            scope.Dispatch(() => { view.OnStart(fresh); entity.MyStart(); });
        }

        private static void SupplySharedStack(MyFightStatusAgent agent, FightBattleStatusViewState snapshot)
        {
            // The count comes from the rule transition, before later consumption;
            // the native client view only chooses its authored stack playable.
            if (snapshot.HasSharedStackCount && snapshot.ShareId > 0)
                agent.StatusToShareStack[snapshot.ShareId] = snapshot.SharedStackCount;
        }

        public object GetService(Type type) => type == typeof(IMyActionEntityLookup) ? this
            : type == typeof(IMyPlayableManager) ? scope : null;
        public void Inject(object value)
        {
            if (value is ECFightStatusPlayableView status) status.MyPlayableManager = scope;
            else if (value is ECStatusInvokedEventSourceView) { }
            else throw new InvalidOperationException("Unbound original character-status EC view: " + value?.GetType().FullName);
        }

        private void End(long key)
        {
            deferred.Remove(key);
            if (!leases.TryGetValue(key, out var lease)) return;
            leases.Remove(key);
            scope.Dispatch(() => { lease.Entity.End(null); lease.View.OnEnd(); lease.Entity.Remove(null); });
            lease.Entity.gameObject.SetActive(false);
            UnityEngine.Object.Destroy(lease.Entity.gameObject);
        }

        public void Dispose()
        {
            if (disposed) return;
            pending.Clear(); deferred.Clear();
            foreach (long key in new List<long>(leases.Keys)) End(key);
            foreach (var agent in ownedAgents) if (agent) UnityEngine.Object.Destroy(agent);
            ownedAgents.Clear(); UnityEngine.Object.Destroy(staging); disposed = true;
        }
    }
}
