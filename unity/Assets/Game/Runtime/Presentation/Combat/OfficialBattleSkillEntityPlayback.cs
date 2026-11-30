using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Offline.World.NativeMap14EntityLifecycle;

namespace Zjcs.Presentation.Combat
{
    internal sealed class OfficialBattleHitScopeOrigin : MonoBehaviour
    {
        internal EcEntityIdentifier HitId;
    }

    /// <summary>Projects settled cast inputs into the original MyFightSkill lifecycle.</summary>
    public sealed partial class OfficialBattleSkillEntityPlayback : IFightHitViewServices, IFightHitViewArrivalObserver, IFightHitViewArrivalDeferrer, IFightHitScopeOriginObserver, IServiceProvider, IECViewInjection, IDisposable
    {
        private sealed class Grid : ECGridTransformData
        {
            public Pos2d Position;
            public Direction Facing;
            public bool Mirrored;
            public Func<Pos2d, Vector3> ToPosition;
            public Func<Vector3, Pos2d> ToGrid;
            public readonly HashSet<IGridTransformPosUpdatedEventReceiver> Receivers =
                new HashSet<IGridTransformPosUpdatedEventReceiver>();
            public override Pos2d Pos => Position;
            public override Direction Direction => Facing;
            public override bool FlipX => Mirrored;
            public override ECGridTransformInfo Info => null;
            public override Vector3 GridToPosition(Pos2d pos) => ToPosition(pos);
            public override Pos2d PositionToGrid(Vector3 pos) => ToGrid(pos);
            public override void AddPosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver value) => Receivers.Add(value);
            public override void RemovePosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver value) => Receivers.Remove(value);
        }

        private sealed class EntityData : ECViewEntityData
        {
            public int TypeId;
            public EcEntityIdentifier Identifier;
            public Grid Grid;
            public SkillState Skill;
            public BattleRoleFightViewData RoleFight;
            public OfficialBattleSkillPrefabData Additional;
            public override int ClassId => TypeId;
            public override EcEntityIdentifier Id => Identifier;
            public override T GetComponent<T>()
            {
                object value = typeof(T) == typeof(ECGridTransformData) ? Grid
                    : typeof(T) == typeof(FightSkillComponent) ? Skill
                    : typeof(T) == typeof(BattleRoleFightViewData) ? RoleFight : null;
                return value == null ? Additional == null ? default : Additional.GetComponent<T>() : (T)value;
            }
        }

        private sealed class SkillInfo : FightSkillComponentInfo
        {
            public FightBattleSkillCastPresentation Cast;
            public override bool FlipSource => Cast.FlipSource;
            public override bool IsEntityTargetType() => Cast.SkillTargetType == 1
                || Cast.SkillTargetType == 4 || Cast.SkillTargetType == 5;
        }

        private sealed class SkillState : FightSkillComponent
        {
            public FightBattleSkillCastEvent Cast;
            public EntityData Data;
            public readonly SkillInfo Configuration = new SkillInfo();
            public override EcEntityIdentifier SrcEntityId => Cast.IsPetSupport ? PetId(Cast.ActorId) : UnitId(Cast.ActorId);
            public override EcEntityIdentifier TargetId => UnitId(Cast.Presentation.TargetId);
            public override Pos2d TargetPos => new Pos2d(Cast.Presentation.TargetX, Cast.Presentation.TargetY);
            public override int SkillSlot => Cast.IsPetSupport ? -2 - Cast.Slot : Cast.Slot;
            public override bool Interrupted => false;
            public override ECViewEntityData Entity => Data;
            public override FightSkillComponentInfo Info => Configuration;
        }

        private sealed class UnitLease
        {
            public Transform Transform;
            public MyEntity Entity;
            public MyGridTransform GridView;
            public ECGridTransformData PreviousGrid;
            public Grid Projection;
            public MyFightSkillAgent SkillAgent;
            public Action<MyFightSkill> SkillApplied, SkillEnded;
            public readonly List<Component> Added = new List<Component>();
        }

        private sealed class ActiveCast
        {
            public MyEntity Entity;
            public EcEntityIdentifier Id;
            public FightBattleSkillCastEvent Cast;
            public readonly HashSet<FightBattleHitSelectionSnapshot> ScheduledHits = new HashSet<FightBattleHitSelectionSnapshot>();
            public readonly HashSet<int> ScheduledDamages = new HashSet<int>();
            public float Remaining;
            public bool Removed, LiveCompletionReceived;
        }

        private sealed class ActionBoundary
        {
            public float Remaining;
            public Action Completed;
        }
        private readonly List<ActionBoundary> actionBoundaries = new List<ActionBoundary>();

        private readonly Transform root;
        private readonly OfficialBattleEntityPositionContainer positionContainer;
        private readonly OfficialBattleGridMapper gridMapper;
        internal Zjcs.Official.StoryGroundEffects.IPlayableGroundEffectHost GroundEffects { get; }
        private readonly FightOfficialCombatCatalog combatCatalog;
        private readonly OfficialBattleNativeEntityLoader skillViews;
        private readonly OfflineBattleNativePlayableScope scope;
        private readonly Func<int, FightBattleUnitState> unitState;
        private readonly OfficialBattleHitReceiptPlayback receiptHits;
        private readonly OfficialBattleDamageReceiptPlayback receiptDamages;
        private readonly Dictionary<int, UnitLease> units = new Dictionary<int, UnitLease>();
        private readonly Dictionary<int, UnitLease> pets = new Dictionary<int, UnitLease>();
        private OfficialBattlePetFollowerCatalog petCatalog;
        private readonly Dictionary<EcEntityIdentifier, MyEntity> entities = new Dictionary<EcEntityIdentifier, MyEntity>();
        private readonly HashSet<int> nativeGridIds = new HashSet<int>();
        private readonly List<ActiveCast> casts = new List<ActiveCast>();
        private int serial;
        private bool disposed;

        // FightSkillListDataEntityProvider forwards these original agent events
        // by slot. Keep the unit identity so another unit cannot alter the HUD.
        public event Action<int, int> SkillStarted;
        public event Action<int, int> SkillEnded;
        // Original pet provider consumes FightSkillAgentComponent.OnSkillStarted,
        // including negative-slot casts. Preserve the source item separately
        // from MyFightSkill's main-slot-only applied/ended notifications.
        public event Action<FightBattleSkillCastEvent> CastStarted;
        /// <summary>An original skill-graph leaf has started for this exact live cast.</summary>
        public event Action<FightBattleSkillCastEvent, EcEntityIdentifier, GameObject, MyPlayable> SkillGraphPlayableStarted;

        // Raised when the original hit view reaches its centre or starts a scope playable.
        public event Action<EcEntityIdentifier, EcEntityIdentifier, Pos2d, int> HitViewArrived;

        // Receipt-backed hits retain their actual cast, selection and effect-centre identity.
        public event Action<FightBattleSkillCastEvent, FightBattleHitSelectionSnapshot, int, Pos2d, int>
            HitSelectionViewArrived;

        /// <summary>An original hit-graph leaf started for its exact selected centre.</summary>
        public event Action<FightBattleSkillCastEvent, FightBattleHitSelectionSnapshot, int, GameObject, MyPlayable>
            HitGraphPlayableStarted;

        internal event Func<EcEntityIdentifier, EcEntityIdentifier, Action, bool> HitViewDeferralRequested;

        bool IFightHitViewArrivalDeferrer.DeferHitView(EcEntityIdentifier skillId, EcEntityIdentifier hitId, Action resume)
        {
            var handlers = HitViewDeferralRequested;
            if (handlers == null) return false;
            foreach (Func<EcEntityIdentifier, EcEntityIdentifier, Action, bool> handler in handlers.GetInvocationList())
                if (handler(skillId, hitId, resume)) return true;
            return false;
        }

        internal bool TryGetHitIdentity(GameObject target, out EcEntityIdentifier id)
        {
            id = default;
            if (!target || !target.TryGetComponent<MyEntity>(out var entity) || !receiptHits.TryGetOrigin(entity.Id, out _))
                return false;
            id = entity.Id;
            return true;
        }

        internal bool HasLiveHit(EcEntityIdentifier id) => hitViews != null && hitViews.GetEntity(id) != null;

        void IFightHitViewArrivalObserver.HitViewArrived(EcEntityIdentifier skillId,
            EcEntityIdentifier hitId, Pos2d position, int scopeIndex)
        {
            HitViewArrived?.Invoke(skillId, hitId, position, scopeIndex);
            if (receiptHits.TryGetOrigin(hitId, out var origin))
                HitSelectionViewArrived?.Invoke(origin.Cast, origin.Selection, origin.CenterIndex, position, scopeIndex);
        }

        public OfficialBattleSkillEntityPlayback(Transform root, OfficialBattleGridMapper gridMapper,
            OfflineBattleNativePlayableScope scope, Func<int, FightBattleUnitState> unitState)
        {
            this.root = root ?? throw new ArgumentNullException(nameof(root));
            this.gridMapper = gridMapper ?? throw new ArgumentNullException(nameof(gridMapper));
            GroundEffects = new OfficialBattleGroundEffectLibrary(() => this.gridMapper);
            this.scope = scope ?? throw new ArgumentNullException(nameof(scope));
            this.unitState = unitState ?? throw new ArgumentNullException(nameof(unitState));
            combatCatalog = OfficialCombatAssetCatalog.LoadDefault().Load();
            var containerRoot = new GameObject("Battle presentation entity coordinates");
            containerRoot.transform.SetParent(root, false);
            positionContainer = containerRoot.AddComponent<OfficialBattleEntityPositionContainer>();
            positionContainer.EntitySlot = root;
            skillViews = new OfficialBattleNativeEntityLoader(root, positionContainer, scope, true,
                PrepareSkillInstance, PrepareBoundSkill);
            moveViews = new OfficialBattleMoveActionPlayback(root, positionContainer, scope, GetEntity);
            receiptHits = new OfficialBattleHitReceiptPlayback(this, combatCatalog);
            receiptDamages = new OfficialBattleDamageReceiptPlayback(root, positionContainer, this, scope, combatCatalog);
            this.scope.NativePlayableStarted += OnNativePlayableStarted;
        }

        public MyEntity GetEntity(EcEntityIdentifier id) =>
            entities.TryGetValue(id, out var entity) ? entity
                : skillViews.GetEntity(id) ?? hitViews?.GetEntity(id) ?? moveViews?.GetEntity(id)
                    ?? receiptDamages.GetEntity(id);

        private void OnNativePlayableStarted(GameObject prefab, MyPlayable playable)
        {
            if (playable != null && playable.myTarget != null)
            {
                bool hasHit = playable.myTarget.TryGetComponent<MyEntity>(out var hitEntity);
                OfficialBattleHitScopeOrigin scopeOrigin = null;
                bool hasScope = !hasHit && playable.myTarget.TryGetComponent(out scopeOrigin);
                var hitId = hasHit ? hitEntity.Id : hasScope ? scopeOrigin.HitId : default;
                if ((hasHit || hasScope) && receiptHits.TryGetOrigin(hitId, out var origin))
                    HitGraphPlayableStarted?.Invoke(origin.Cast, origin.Selection, origin.CenterIndex, prefab, playable);
            }
            if (!(playable.TryGetParam("Skill") is GameObject skillObject)
                || !skillObject || !skillObject.TryGetComponent<MyEntity>(out var skillEntity)) return;
            var active = casts.Find(value => !value.Removed && ReferenceEquals(value.Entity, skillEntity));
            if (active != null) SkillGraphPlayableStarted?.Invoke(active.Cast, active.Id, prefab, playable);
        }

        void IFightHitScopeOriginObserver.HitScopeCreated(EcEntityIdentifier hitId, GameObject scope)
        {
            if (scope) scope.AddComponent<OfficialBattleHitScopeOrigin>().HitId = hitId;
        }

        public MyEntity EnsureUnit(int id, Transform transform) => nativeGridIds.Contains(id)
            ? entities[UnitId(id)] : BindUnit(id, transform).Entity;

        public void RegisterGrid(int id, MyEntity entity)
        {
            if (entity == null || entities.ContainsKey(UnitId(id)))
                throw new InvalidOperationException("Native battle grid identity is already registered: " + id);
            nativeGridIds.Add(id);
            entities.Add(UnitId(id), entity);
            if (!entity.GetComponent<MyFightRoleFight>())
                entity.gameObject.AddComponent<MyFightRoleFight>().Component = new BattleRoleFightViewData();
            damageUI?.Register(entity);
        }

        public void RemoveGrid(int id)
        {
            if (nativeGridIds.Remove(id))
            {
                damageUI?.Remove(entities[UnitId(id)]);
                entities.Remove(UnitId(id));
            }
        }

        public Vector3 GridToPos(Pos2d position) => root.InverseTransformPoint(
            gridMapper.GridToWorld(new FightGridPoint(position.X, position.Y)));

        public Vector3 ToWorldPos(Vector3 position) => root.TransformPoint(position);

        private OfficialBattleHitEntityPlayback hitViews;

        public MyEntity CreateHit(ECViewEntityData data)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            hitViews ??= new OfficialBattleHitEntityPlayback(root, positionContainer, this, scope);
            return hitViews.Create(data);
        }

        public void RemoveHit(EcEntityIdentifier id) => hitViews?.Remove(id);

        internal Pos2d PositionToGrid(Vector3 position)
        {
            FightGridPoint point = gridMapper.WorldToGrid(root.TransformPoint(position));
            return new Pos2d(point.X, point.Y);
        }

        public EcEntityIdentifier Start(FightBattleSkillCastEvent cast, Transform source, Transform target,
            IReadOnlyDictionary<int, FightBattleDamageEvent> damageReceipts = null, Action onActionCompleted = null)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            if (cast.Presentation == null)
                throw new InvalidOperationException("A native skill requires its creation-time presentation snapshot.");
            var sourcePosition = new Pos2d(cast.Presentation.SourceX, cast.Presentation.SourceY);
            var sourceFacing = Facing(cast.Presentation.FacingIndex);
            if (!nativeGridIds.Contains(cast.ActorId) || cast.IsPetSupport)
            {
                var sourceLease = BindUnit(cast.ActorId, source, cast.IsPetSupport);
                sourceLease.Projection.Position = sourcePosition;
                sourceLease.Projection.Mirrored = cast.Presentation.FlipX;
                // MyFightSkill.DoSourceTurn resets the source grid scale from the
                // cast snapshot before the original playable starts. Apply that
                // same operation here at the dispatch boundary so a source that
                // turned after the scene refresh cannot render one mirror while
                // the skill graph uses the other.
                sourceLease.GridView?.ResetScale();
            }
            // Original grid prefabs already own their bound transform and its event
            // subscriptions. A child cast must not replace that component projection.
            if (cast.Presentation.TargetId > 0 && target != null && !nativeGridIds.Contains(cast.Presentation.TargetId))
                BindUnit(cast.Presentation.TargetId, target);
            var state = new SkillState { Cast = cast };
            state.Configuration.Cast = cast.Presentation;
            state.Data = new EntityData { TypeId = cast.SkillEntityId,
                Identifier = new EcEntityIdentifier(2, ++serial), Skill = state,
                Additional = new OfficialBattleSkillPrefabData(combatCatalog, cast.SkillEntityId),
                Grid = new Grid { Position = cast.Presentation.HasEntityPosition
                        ? new Pos2d(cast.Presentation.EntityX, cast.Presentation.EntityY) : sourcePosition,
                    Facing = sourceFacing, Mirrored = cast.Presentation.FlipX,
                    ToPosition = GridToPos, ToGrid = PositionToGrid } };
            var entity = skillViews.Create(state.Data);
            var activeCast = new ActiveCast { Entity = entity, Id = state.Data.Identifier, Cast = cast,
                Remaining = cast.Presentation.Duration < 0f ? float.PositiveInfinity : cast.Presentation.Duration };
            if (cast.HitSelections != null)
                foreach (var selection in cast.HitSelections) activeCast.ScheduledHits.Add(selection);
            if (cast.DamageEventIds != null)
                foreach (int damageId in cast.DamageEventIds) activeCast.ScheduledDamages.Add(damageId);
            casts.Add(activeCast);
            if (damageUI != null) scope.Dispatch(() => damageUI.SkillCostHp(cast, state.Data.Identifier));
            scope.Dispatch(entity.MyStart);
            if (damageUI != null) scope.Dispatch(() => damageUI.Replay(cast, state.Data.Identifier));
            receiptHits.Enqueue(cast, state.Data.Identifier);
            receiptDamages.Enqueue(cast, state.Data.Identifier, damageReceipts, sourceFacing, cast.Presentation.FlipX);
            CastStarted?.Invoke(cast);
            if (onActionCompleted != null && cast.Presentation.ActionDuration >= 0f)
                actionBoundaries.Add(new ActionBoundary { Remaining = cast.Presentation.ActionDuration, Completed = onActionCompleted });
            // Return the assigned identity, not the pooled object whose Id can
            // change on reuse. Dependent views belong to this exact cast.
            return state.Data.Identifier;
        }

        /// <summary>Updates a live cast's final lifetime while its executor is suspended.</summary>
        public void CompleteLiveCast(FightBattleSkillCastEvent cast, EcEntityIdentifier skillId, float elapsedSinceCast)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            if (cast == null) throw new ArgumentNullException(nameof(cast));
            if (float.IsNaN(elapsedSinceCast) || float.IsInfinity(elapsedSinceCast) || elapsedSinceCast < 0f)
                throw new ArgumentOutOfRangeException(nameof(elapsedSinceCast));
            var active = casts.Find(value => value.Id.Equals(skillId));
            if (active == null || !ReferenceEquals(active.Cast, cast) || cast.Presentation == null)
                throw new InvalidOperationException("The completed cast is not the active skill entity.");
            if (active.LiveCompletionReceived)
                throw new InvalidOperationException("The live cast duration was already completed.");
            float duration = cast.Presentation.Duration;
            if (float.IsNaN(duration) || float.IsInfinity(duration))
                throw new InvalidOperationException("The cast duration must be finite.");
            if (!active.Removed)
                active.Remaining = duration < 0f ? float.PositiveInfinity : Mathf.Max(0f, duration - elapsedSinceCast);
            active.LiveCompletionReceived = true;
        }

        /// <summary>
        /// Queues one original selection for an already-started live cast. The host must
        /// hold the selecting executor while this method reads its cast and selection.
        /// </summary>
        public void QueueSelectedHit(FightBattleSkillCastEvent cast, EcEntityIdentifier skillId,
            FightBattleHitSelectionSnapshot selection, float elapsedSinceCast)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            if (cast == null) throw new ArgumentNullException(nameof(cast));
            if (selection == null) throw new ArgumentNullException(nameof(selection));
            if (float.IsNaN(elapsedSinceCast) || float.IsInfinity(elapsedSinceCast) || elapsedSinceCast < 0f)
                throw new ArgumentOutOfRangeException(nameof(elapsedSinceCast));
            var active = casts.Find(value => !value.Removed && value.Id.Equals(skillId));
            if (active == null || !ReferenceEquals(active.Cast, cast)
                || cast.HitSelections == null || !cast.HitSelections.Contains(selection))
                throw new InvalidOperationException("The selected hit does not belong to this active cast.");
            if (!active.ScheduledHits.Add(selection))
                throw new InvalidOperationException("The selected hit has already been queued for this cast.");
            receiptHits.EnqueueSelection(cast, selection, skillId, elapsedSinceCast);
        }

        /// <summary>
        /// Starts the original damage entity at impact when its result is complete. The host
        /// must keep the executor suspended while this method reads the actual receipt.
        /// </summary>
        public bool QueueSettledDamage(FightBattleSkillCastEvent cast, EcEntityIdentifier skillId,
            FightBattleDamageEvent damage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            if (cast == null) throw new ArgumentNullException(nameof(cast));
            if (damage == null) throw new ArgumentNullException(nameof(damage));
            var active = casts.Find(value => !value.Removed && value.Id.Equals(skillId));
            if (active == null || !ReferenceEquals(active.Cast, cast) || cast.DamageEventIds == null
                || !cast.DamageEventIds.Contains(damage.DamageId) || damage.IsSkillCost
                || damage.SourceId != cast.ActorId || damage.SkillEntityId != cast.SkillEntityId)
                throw new InvalidOperationException("The damage does not belong to this active cast.");
            if (!OfficialBattleDamageReceiptPlayback.CanCreate(damage)) return false;
            if (!active.ScheduledDamages.Add(damage.DamageId))
                throw new InvalidOperationException("The damage has already been queued for this cast.");
            if (receiptDamages.EnqueueImpact(cast, skillId, damage,
                Facing(cast.Presentation.FacingIndex), cast.Presentation.FlipX)) return true;
            active.ScheduledDamages.Remove(damage.DamageId);
            return false;
        }

        public bool QueueUnresolvedDamage(FightBattleSkillCastEvent cast, EcEntityIdentifier skillId,
            FightBattleDamageEvent damage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            if (cast == null) throw new ArgumentNullException(nameof(cast));
            if (damage == null) throw new ArgumentNullException(nameof(damage));
            var active = casts.Find(value => !value.Removed && value.Id.Equals(skillId));
            if (active == null || !ReferenceEquals(active.Cast, cast) || cast.DamageEventIds == null
                || !cast.DamageEventIds.Contains(damage.DamageId) || damage.IsSkillCost
                || damage.SourceId != cast.ActorId || damage.SkillEntityId != cast.SkillEntityId)
                throw new InvalidOperationException("The damage does not belong to this active cast.");
            if (damage.HasDamageTriggerStatus) return false;
            if (!active.ScheduledDamages.Add(damage.DamageId))
                throw new InvalidOperationException("The damage has already been queued for this cast.");
            if (receiptDamages.EnqueueUnresolvedImpact(cast, skillId, damage,
                Facing(cast.Presentation.FacingIndex), cast.Presentation.FlipX)) return true;
            active.ScheduledDamages.Remove(damage.DamageId);
            return false;
        }

        public bool ResolveDamageStatus(FightBattleDamageEvent damage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            return receiptDamages.ResolveImpactStatus(damage);
        }

        // Original ECViewDriver injects its serialized views during Awake.
        // The loader holds new roots inactive until these bindings and Bind finish.
        private void PrepareSkillInstance(GameObject instance)
        {
            var skill = instance.GetComponent<MyFightSkill>();
            if (!skill) throw new InvalidOperationException("Original skill prefab has no MyFightSkill.");
            skill.ViewServices = this; skill.myPlayableManager = scope;
            OfficialBattleCurrentViewBinding.Prepare(instance, this);
        }

        private void PrepareBoundSkill(MyEntity entity)
        {
            var data = (EntityData)entity.Entity;
            var context = new OfficialBattleSkillSourceStatusSnapshot(data.Skill.Cast.Presentation,
                data.Skill.SrcEntityId, combatCatalog);
            foreach (var driver in entity.GetComponentsInChildren<ECViewDriver>(true))
            {
                var view = driver.GetView<ECPlayableOverrideView>();
                if (view != null) view.StatusServices = context;
            }
            foreach (var view in entity.GetComponents<PlayableOverrideByStatusStack>()) view.StatusServices = context;
            foreach (var view in entity.GetComponents<MyFightHitExtDelayInfoOverriderByStatusStack>()) view.StatusServices = context;
        }

        public object GetService(Type type) => null;
        public void Inject(object value)
        {
            if (value is ECPlayableSupporterView playable)
            { playable.MyPlayableManager = scope; playable.ServiceProvider = this; }
            else if (value is ECFightSkillView skill)
            { skill.MyPlayableManager = scope; skill.ViewServices = this; }
            else if (value is ECFightDamageView damage)
            { damage.MyPlayableManager = scope; damage.ViewServices = this; }
            else if (value is ECFightHitView hit)
            { hit.MyPlayableManager = scope; hit.ViewServices = this; }
            else if (value is ECPlayableOverrideView overrides)
            { overrides.ViewServices = this; }
            else throw new InvalidOperationException("Unbound original skill entity view: " + value?.GetType().FullName);
        }

        // Split native updates at entity removal as well as cast creation. Original
        // MyFightSkill.OnRemove publishes ended and detaches interruption; it does not stop graphs.
        public void Tick(float deltaTime)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            if (float.IsNaN(deltaTime) || float.IsInfinity(deltaTime) || deltaTime < 0f)
                throw new ArgumentOutOfRangeException(nameof(deltaTime));
            float remaining = deltaTime;
            while (true)
            {
                float next = float.PositiveInfinity;
                foreach (var cast in casts) if (!cast.Removed) next = Mathf.Min(next, cast.Remaining);
                foreach (var boundary in actionBoundaries) next = Mathf.Min(next, boundary.Remaining);
                next = Mathf.Min(next, moveViews.NextDelay);
                next = Mathf.Min(next, receiptHits.NextDelay);
                next = Mathf.Min(next, receiptDamages.NextDelay);
                float elapsed = Mathf.Min(next, remaining);
                if (elapsed > 0f) scope.Tick(elapsed);
                moveViews.Advance(elapsed);
                receiptHits.Advance(elapsed);
                receiptDamages.Advance(elapsed);
                foreach (var cast in casts) if (!cast.Removed) cast.Remaining -= elapsed;
                foreach (var boundary in actionBoundaries) boundary.Remaining -= elapsed;
                remaining -= elapsed;
                // Hits due at a cast's final boundary still resolve that exact
                // skill identity before the original skill returns to its pool.
                receiptHits.DispatchDue();
                receiptDamages.DispatchDue();
                foreach (var cast in casts)
                    if (!cast.Removed && cast.Remaining <= 0f) Remove(cast);
                for (int index = actionBoundaries.Count - 1; index >= 0; index--)
                    if (actionBoundaries[index].Remaining <= 0f)
                    {
                        var boundary = actionBoundaries[index]; actionBoundaries.RemoveAt(index);
                        boundary.Completed();
                    }
                if (remaining <= 0f) break;
            }
        }

        private UnitLease BindUnit(int id, Transform transform, bool pet = false)
        {
            var leases = pet ? pets : units;
            var identifier = pet ? PetId(id) : UnitId(id);
            if (leases.TryGetValue(id, out var lease))
            {
                if (lease.Transform == transform) return lease;
                ReleaseUnit(lease);
            }
            lease = new UnitLease { Transform = transform,
                Projection = new Grid { ToPosition = GridToPos, ToGrid = PositionToGrid } };
            var state = unitState(id) ?? throw new InvalidOperationException("Native skill unit state is missing: " + id);
            lease.Projection.Position = new Pos2d(state.X, state.Y);
            lease.Projection.Mirrored = state.HasFlipX ? state.FlipX : state.Direction == 1;
            T Bind<T>() where T : Component
            {
                var value = transform.GetComponent<T>();
                if (value == null) { value = transform.gameObject.AddComponent<T>(); lease.Added.Add(value); }
                return value;
            }
            lease.Entity = Bind<MyEntity>();
            lease.GridView = Bind<MyGridTransform>();
            lease.PreviousGrid = lease.GridView.Component;
            // Role grid rotation is independent of the cast/action direction parameter.
            // The original movement StartImpl changes FlipX, not grid Direction. Keep
            // an existing grid's orientation, or the original new-grid default (Up),
            // so End.ResetRotation cannot rotate the character towards its skill aim.
            lease.Projection.Facing = lease.PreviousGrid?.Direction ?? Direction.Up;
            lease.SkillAgent = Bind<MyFightSkillAgent>();
            var fightRole = Bind<MyFightRoleFight>();
            if (!pet)
            {
                lease.SkillApplied = skill => SkillStarted?.Invoke(id, skill.Component.SkillSlot);
                lease.SkillEnded = skill => SkillEnded?.Invoke(id, skill.Component.SkillSlot);
                lease.SkillAgent.OnSkillApplied += lease.SkillApplied;
                lease.SkillAgent.OnSkillEnded += lease.SkillEnded;
            }
            int typeId = OfficialBattleSceneBindings.EntityId(state);
            if (pet)
            {
                petCatalog ??= OfficialBattlePetFollowerCatalog.Load();
                typeId = petCatalog.Find(state.PetEnergy.PetClassId)?.entityId
                    ?? throw new InvalidOperationException("Original native pet source is unavailable.");
            }
            var materialProperty = OfficialBattleActorMaterialBinding.Bind(transform, typeId);
            if (materialProperty) lease.Added.Add(materialProperty);
            if (lease.Added.Contains(lease.Entity))
                lease.Entity.Bind(positionContainer, new EntityData { TypeId = typeId,
                    Identifier = identifier, Grid = lease.Projection, RoleFight = new BattleRoleFightViewData() }, true);
            else if (lease.Added.Contains(fightRole)) fightRole.Component = new BattleRoleFightViewData();
            lease.GridView.Component = lease.Projection;
            // Only configure a grid view owned by this adapter. Existing official
            // entity views retain their own serialized flip-transform binding.
            if (lease.Added.Contains(lease.GridView)) lease.GridView.BindFlipTransform(transform);
            leases[id] = lease;
            entities[identifier] = lease.Entity;
            damageUI?.Register(lease.Entity);
            return lease;
        }

        private void Remove(ActiveCast cast)
        {
            cast.Removed = true;
            if (cast.Entity != null) skillViews.Remove(cast.Entity.Id);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            scope.NativePlayableStarted -= OnNativePlayableStarted;
            damageUI?.Dispose(); damageUI = null; damageUITarget = null;
            moveViews.Dispose();
            receiptHits.Dispose();
            receiptDamages.Dispose();
            disperseReceipts.Clear();
            hitViews?.Dispose();
            hitViews = null;
            foreach (var cast in casts) if (!cast.Removed) Remove(cast);
            // Original entity FIFO pools release only after all live removals.
            skillViews.Dispose();
            scope.Dispose();
            casts.Clear();
            actionBoundaries.Clear();
            foreach (var lease in units.Values) ReleaseUnit(lease);
            foreach (var lease in pets.Values) ReleaseUnit(lease);
            units.Clear(); pets.Clear(); entities.Clear(); nativeGridIds.Clear();
            if (positionContainer) Destroy(positionContainer.gameObject);
        }

        private void ReleaseUnit(UnitLease lease)
        {
            damageUI?.Remove(lease.Entity);
            if (lease.SkillAgent != null)
            {
                lease.SkillAgent.OnSkillApplied -= lease.SkillApplied;
                lease.SkillAgent.OnSkillEnded -= lease.SkillEnded;
            }
            if (lease.GridView != null) lease.GridView.Component = lease.PreviousGrid;
            for (int i = lease.Added.Count - 1; i >= 0; i--) if (lease.Added[i] != null) Destroy(lease.Added[i]);
        }

        private static void Destroy(UnityEngine.Object value)
        {
            if (Application.isPlaying) UnityEngine.Object.Destroy(value);
            else UnityEngine.Object.DestroyImmediate(value);
        }

        private static EcEntityIdentifier UnitId(int id) => new EcEntityIdentifier(1, id);
        private static EcEntityIdentifier PetId(int ownerId) => new EcEntityIdentifier(3, ownerId);
        private static Direction Facing(int index)
        {
            switch (index)
            {
                case 0: return Direction.Down;
                case 1: return Direction.Left;
                case 2: return Direction.Up;
                case 3: return Direction.Right;
                default: throw new ArgumentOutOfRangeException(nameof(index));
            }
        }
    }
}
