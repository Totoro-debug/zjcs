using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.Combat
{
    /// <summary>Recorded entity notifications feed the same scene, skill, hit and damage views as live battles.</summary>
    public sealed class OfficialBattleRecordedEntityPlayback : IDisposable
    {
        private sealed class HitGrid : FightHitGridTransformData
        {
            public Pos2d Position;
            public Direction Facing;
            public bool Mirrored;
            public FightBattleHitScopeTransform Center;
            public OfficialBattleSkillEntityPlayback Views;
            public override Pos2d Pos => Position;
            public override Direction Direction => Facing;
            public override bool FlipX => Mirrored;
            public override ECGridTransformInfo Info => null;
            public override Vector3 GridToPosition(Pos2d value) => Views.GridToPos(value);
            public override Pos2d PositionToGrid(Vector3 value) => Views.PositionToGrid(value);
            public override void AddPosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver value) { }
            public override void RemovePosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver value) { }
            public override Pos2d LocalToWorldPos(Pos2d value)
            {
                var result = FightGridTransformMath.CalcLocalToWorldPos(new FightGridPoint(value.X, value.Y),
                    new FightGridPoint(Pos.X, Pos.Y), Center?.RealCenterX ?? 0, Center?.RealCenterY ?? 0,
                    (int)Facing, Mirrored);
                return new Pos2d(result.X, result.Y);
            }
        }

        private sealed class SoundObserver : IProfessionSoundHost
        {
            public IProfessionSoundHost Source;
            public Action<uint> Posted;
            public uint PostEvent(uint eventId, GameObject emitter)
            {
                uint playingId = Source.PostEvent(eventId, emitter);
                Posted?.Invoke(playingId);
                return playingId;
            }
        }

        private sealed class Cast
        {
            public FightBattleSkillCastEvent Event;
            public EcEntityIdentifier Id;
        }

        private readonly FightBattleCheckpoint checkpoint;
        private readonly FightDamageSettlement health = new FightDamageSettlement();
        private readonly FightOfficialCombatCatalog rules;
        private readonly OfficialBattleSceneView scene;
        private readonly OfficialBattleSkillEntityPlayback entities;
        private readonly OfficialBattleSkillGraphPlayback graphs;
        private readonly OfficialBattleDamageEntityPlayback damages;
        private readonly GameObject damageCoordinates;
        private readonly OfficialBattleStatusPlayback statuses;
        private readonly OfflineBattleNativePlayableScope scope;
        private readonly OfflineBattleWwiseRuntime.Lease soundScene;
        private readonly OfficialBattleNativeAnimationLibrary models;
        private readonly OfficialBattleCameraView cameraView;
        private readonly IDisposable renderPipeline;
        private readonly Dictionary<int, Cast> casts = new Dictionary<int, Cast>();
        private readonly Dictionary<int, EcEntityIdentifier> hits = new Dictionary<int, EcEntityIdentifier>();
        private readonly Dictionary<int, EcEntityIdentifier> movements = new Dictionary<int, EcEntityIdentifier>();
        private readonly HashSet<int> damageIds = new HashSet<int>();
        private readonly Dictionary<int, FightBattleStatusViewEvent> statusEvents = new Dictionary<int, FightBattleStatusViewEvent>();
        private readonly Dictionary<int, Dictionary<string, object>> raw = new Dictionary<int, Dictionary<string, object>>();
        private bool disposed;

        public int UnitCount => checkpoint.Units.Count;
        public int SkillsStarted { get; private set; }
        public int HitsStarted { get; private set; }
        public int DamagesStarted { get; private set; }
        public int MovementsStarted { get; private set; }
        public int StatusCount => statuses.Count;
        public int NativePlayablesStarted { get; private set; }
        public int StatusesStarted { get; private set; }
        public int SoundEvents { get; private set; }
        public int SoundPlaybacksStarted { get; private set; }
        public readonly HashSet<int> PlayedSkillClasses = new HashSet<int>();
        public FightBattleCheckpoint State => checkpoint;
        public Transform UnitTransform(int id) => scene.TryGetUnitTransform(id);

        public OfficialBattleRecordedEntityPlayback(Transform root, Transform hudRoot, FightBattleGrid grid,
            OfficialBattleModelCatalog catalog, int stageId, int stageType, Camera camera, int gameId)
        {
            checkpoint = new FightBattleCheckpoint { StageId = stageId, StageType = stageType, Grid = grid };
            try
            {
                var pipeline = Resources.Load<OfficialBattleRenderPipelineAssets>("Combat/OfficialBattleRenderPipelineAssets");
                if (pipeline) renderPipeline = pipeline.Enter();
                rules = OfficialCombatAssetCatalog.LoadDefault().Load();
                var mapper = new OfficialBattleGridMapper(root, grid);
                soundScene = OfflineBattleWwiseRuntime.Acquire(camera.transform, gameId);
                var sound = new SoundObserver { Source = soundScene.SoundHost, Posted = playing => {
                    SoundEvents++; if (playing != 0) SoundPlaybacksStarted++;
                } };
                scope = new OfflineBattleNativePlayableScope(root, sound);
                models = OfficialBattleNativeAnimationLibrary.LoadDefault();
                entities = new OfficialBattleSkillEntityPlayback(root, mapper, scope,
                    id => checkpoint.Units.Find(value => value.Id == id));
                scope.NativePlayableStarted += (_, __) => NativePlayablesStarted++;
                graphs = new OfficialBattleSkillGraphPlayback(OfficialBattleSkillGraphCatalog.TryLoadDefault(), scope, entities);
                entities.BindDamageUI(root, stageType);
                var hud = OfficialBattleHudCatalog.LoadDefault();
                scene = new OfficialBattleSceneView(catalog, root, null, mapper, null,
                    OfficialBattleRuntimeController.OrientUnit, hud, hudRoot, models, nativePlayableScope: scope);
                scene.BindMovementActions(graphs);
                scene.BindUnitEndClock(graphs);
                graphs.BindPlayerClonePrefabs(scene.BindPlayerClonePrefab);
                cameraView = new OfficialBattleCameraView(camera, root, gameId, camera.transform.position, UnitTransform);
                cameraView.SetVisible(true);
                graphs.BindSceneHosts(cameraView, scene, scene);
                graphs.BindSourceDeathView(scene);
                entities.BindDamageUITargets(UnitTransform);
                damageCoordinates = new GameObject("Recorded damage entity coordinates");
                damageCoordinates.transform.SetParent(root, false);
                var container = damageCoordinates.AddComponent<OfficialBattleEntityPositionContainer>();
                container.EntitySlot = root;
                damages = new OfficialBattleDamageEntityPlayback(root, container, entities, scope);
                statuses = new OfficialBattleStatusPlayback(checkpoint, root, scope, EnsureBody,
                    id => hud.TryGetStatusSprites(id, out var icon, out _, out _) && icon != null, "Combat/first-promotion-statuses");
            }
            catch { Dispose(); throw; }
        }

        private Transform EnsureBody(int id)
        {
            var body = UnitTransform(id);
            if (body) entities.EnsureUnit(id, body);
            return body;
        }

        public void Add(Dictionary<string, object> data)
        {
            int id = Ref(data, "Id"), classId = Int(data, "ClassId");
            if (raw.ContainsKey(id)) throw new InvalidOperationException("Recorded entity was added twice: " + id);
            raw.Add(id, data);
            var role = Component(data, "FightRoleFightComponent");
            if (role != null)
            {
                var position = Component(data, "GridTransformComponent");
                var point = Obj(position, "MyPos");
                var npc = Component(data, "FightRoleNpcComponent");
                var monster = Component(data, "FightRoleMonsterComponent");
                var state = new FightBattleUnitState { Id = id, RoleEntityId = classId,
                    NpcClassId = Int(npc, "NpcClassId"), MonsterId = Int(monster, "MonsterId"),
                    X = Int(point, "X"), Y = Int(point, "Y"), Hp = Long(role, "Hp"),
                    MaxHp = Long(role, "LastMaxHp"), LastMaxHp = Long(role, "LastMaxHp"),
                    Side = Int(role, "Faction") == 0 ? 1 : 2, Level = Math.Max(1, Int(Component(data, "LevelComponent"), "Level")),
                    CharacterType = npc != null ? 4 : 2, HasFlipX = true, FlipX = Bool(position, "FlipX"),
                    Direction = DirectionIndex(Text(position, "Direction")) };
                var resilience = Component(data, "FightRoleResilienceComponent");
                state.Resilience = Long(resilience, "CurrentResilience");
                state.MaxResilience = Long(resilience, "MaxResilience");
                state.MonsterTemplateId = state.MonsterId;
                state.MonsterType = rules.MonsterType(state.MonsterId);
                if (state.MonsterId > 0)
                {
                    state.MaxHpPlies = rules.MonsterHpPliesFor(state.MonsterId, state.MonsterGroupNo, state.Level);
                    state.BodyOffsets = rules.MonsterBodyOffsets(state.MonsterId);
                }
                checkpoint.Units.Add(state);
                scene.Refresh(checkpoint);
                if (!UnitTransform(id)) throw new InvalidOperationException("Recorded role has no official model: " + classId);
                EnsureBody(id);
                return;
            }
            var skill = Component(data, "FightSkillComponent");
            if (skill != null) { AddSkill(id, classId, data, skill); return; }
            var hit = Component(data, "FightHitFixedComponent") ?? Component(data, "FightHitRandomTargetComponent");
            if (hit != null) { AddHit(id, classId, data, hit); return; }
            var damage = Component(data, "FightDamageComponent");
            if (damage != null) { AddDamage(id, classId, data, damage); return; }
            var movement = Component(data, "FightActionSkillMoveComponent");
            if (movement != null) { AddMovement(id, classId, data, movement); return; }
            var status = Component(data, "FightStatusComponent");
            if (status != null) AddStatus(id, classId, data, status);
        }

        private void AddSkill(int id, int classId, Dictionary<string, object> data, Dictionary<string, object> skill)
        {
            int sourceId = Ref(skill, "SrcEntityId"), targetId = Ref(skill, "TargetId");
            var source = checkpoint.Units.Find(value => value.Id == sourceId)
                ?? throw new InvalidOperationException("Recorded skill source is unavailable: " + sourceId);
            var definition = rules.ReadRecordedSkill(classId, Int(skill, "SkillSlot"), Int(skill, "SrcSkillItemClassId"));
            var target = Obj(skill, "TargetPos");
            var position = Component(data, "GridTransformComponent");
            var point = Obj(position, "MyPos");
            var presentation = FightBattleSkillCastPresentation.Capture(source, definition, null);
            presentation.TargetId = targetId;
            presentation.TargetX = Int(target, "X"); presentation.TargetY = Int(target, "Y");
            presentation.HasEntityPosition = true;
            presentation.EntityX = Int(point, "X"); presentation.EntityY = Int(point, "Y");
            presentation.FacingIndex = DirectionIndex(Text(position, "Direction"));
            presentation.FlipX = Bool(position, "FlipX");
            // The recorded remove notification owns lifetime; no local rule step runs.
            presentation.Duration = -1;
            var cast = new FightBattleSkillCastEvent { ActorId = sourceId, SkillEntityId = classId,
                SkillItemId = Int(skill, "SrcSkillItemClassId"), Slot = Int(skill, "SkillSlot"), Presentation = presentation };
            casts.Add(id, new Cast { Event = cast, Id = entities.Start(cast, EnsureBody(sourceId), EnsureBody(targetId)) });
            SkillsStarted++;
            PlayedSkillClasses.Add(classId);
        }

        private void AddHit(int id, int classId, Dictionary<string, object> data, Dictionary<string, object> hit)
        {
            var cast = casts[Ref(hit, "SkillId")];
            var definition = rules.ReadRecordedSkill(cast.Event.SkillEntityId, -1, 0)
                .HitGraphEntities.Find(value => value.EntityId == classId)
                ?? throw new InvalidOperationException("Recorded hit is absent from its official skill: " + classId);
            var position = Component(data, "GridTransformComponent");
            var point = Obj(position, "MyPos");
            var grid = new HitGrid { Position = new Pos2d(Int(point, "X"), Int(point, "Y")),
                Facing = ParseDirection(Text(position, "Direction")), Mirrored = Bool(position, "FlipX"),
                Center = definition.ScopeTransform, Views = entities };
            var identity = new EcEntityIdentifier(7, id);
            entities.CreateHit(new OfficialBattleHitEntityData(identity, cast.Id, definition, grid,
                new Pos2d(cast.Event.Presentation.SourceX, cast.Event.Presentation.SourceY)));
            hits.Add(id, identity);
            HitsStarted++;
        }

        private void AddDamage(int id, int classId, Dictionary<string, object> data, Dictionary<string, object> damage)
        {
            var cast = casts[Ref(damage, "SkillId")];
            int targetId = Ref(damage, "TargetId");
            EnsureBody(targetId);
            var result = Obj(damage, "DamageResult");
            var flags = Obj(result, "DamageTypeData");
            var position = Obj(result, "Pos");
            var value = new DamageResultParameter { DamageValue = Long(result, "DamageValue"),
                ShieldValue = Long(result, "ShieldValue"), AbsoluteDamage = Long(result, "AbsoluteDamage"),
                Pos = new Pos2d(Int(position, "X"), Int(position, "Y")),
                ResultType = Parse<DamageResultType>(Text(result, "ResultType")),
                SkillElementType = Parse<ElementType>(Text(result, "SkillElementType")),
                IsElementAffect = Bool(result, "IsElementAffect"), ElementConfrontation = Float(result, "ElementConfrontation"),
                DamageTypeData = new DamageTypeData { IsCrit = Bool(flags, "IsCrit"), IsBlock = Bool(flags, "IsBlock"),
                    IsDodge = Bool(flags, "IsDodge"), IsBlinding = Bool(flags, "IsBlinding"), IsImmunity = Bool(flags, "IsImmunity"),
                    IsBreakResilience = Bool(flags, "IsBreakResilience"), IsTrueDamage = Bool(flags, "IsTrueDamage") } };
            var transform = Component(data, "TransformComponent");
            var rotation = Obj(transform, "Rotation");
            var inputPosition = Vec(Obj(transform, "Position"));
            var inputScale = Vec(Obj(transform, "Scale"));
            var gridComponent = Component(data, "GridTransformComponent");
            HitGrid grid = null;
            if (gridComponent != null)
            {
                var point = Obj(gridComponent, "MyPos");
                grid = new HitGrid { Position = new Pos2d(Int(point, "X"), Int(point, "Y")), Views = entities,
                    Facing = ParseDirection(Text(gridComponent, "Direction")), Mirrored = Bool(gridComponent, "FlipX") };
            }
            damages.Create(new OfficialBattleDamageEntityData(new EcEntityIdentifier(8, id), classId, cast.Id,
                new EcEntityIdentifier(1, targetId), value, Bool(damage, "IsDamageTriggerStatus"), inputPosition,
                new Quaternion(Float(rotation, "x"), Float(rotation, "y"), Float(rotation, "z"), Float(rotation, "w")),
                inputScale, grid), new OfficialBattleSkillSourceStatusSnapshot(cast.Event.Presentation,
                    new EcEntityIdentifier(1, cast.Event.ActorId), rules), cast.Event.SkillItemId);
            damageIds.Add(id);
            var target = checkpoint.Units.Find(unit => unit.Id == targetId);
            if (target != null)
            {
                var current = new FightEntityState(target.Id, target.Hp, target.MaxHp);
                health.Apply(id, null, current, value.DamageValue);
                target.Hp = current.Hp;
                scene.Refresh(checkpoint);
            }
            DamagesStarted++;
        }

        private void AddMovement(int id, int classId, Dictionary<string, object> data, Dictionary<string, object> movement)
        {
            int owner = Ref(Component(data, "ActionComponent"), "ApplyId");
            var unit = checkpoint.Units.Find(value => value.Id == owner)
                ?? throw new InvalidOperationException("Recorded movement source is unavailable.");
            var receipt = new FightBattleMovementEvent { UnitId = owner, MoveBehaviourId = classId,
                HasDirection = true, Direction = DirectionIndex(Text(movement, "Direction")), HasFacing = true, EndFlipX = unit.FlipX };
            receipt.Path.Add(new FightGridPoint(unit.X, unit.Y));
            foreach (var value in (List<object>)movement["Path"])
            {
                var point = (Dictionary<string, object>)value;
                receipt.Path.Add(new FightGridPoint(Int(point, "X"), Int(point, "Y")));
            }
            if (receipt.Path.Count == 1) return;
            var last = receipt.Path[receipt.Path.Count - 1];
            // The shared action owns its authored facing update and track; keep the record's logical destination.
            if (!rules.TryGetComponent(classId, "FightActionSkillMoveComponent", out var config))
                throw new InvalidOperationException("Recorded movement configuration is unavailable: " + classId);
            if (Bool(config, "UpdateFlipX"))
            {
                int delta = last.X - receipt.Path[receipt.Path.Count - 2].X;
                if (Bool(config, "ReverseFlipX")) delta = -delta;
                if (delta != 0) receipt.EndFlipX = delta < 0;
            }
            receipt.MoveDuration = Float(config, "MoveDuration");
            receipt.MoveSpeed = Float(config, "MoveSpeed");
            movements.Add(id, entities.StartMovement(receipt, EnsureBody(owner)));
            unit.X = last.X; unit.Y = last.Y; unit.FlipX = receipt.EndFlipX;
            scene.Refresh(checkpoint, new FightBattleStepEvent { ActorId = owner,
                Movements = new List<FightBattleMovementEvent> { receipt } });
            MovementsStarted++;
        }

        private void AddStatus(int id, int classId, Dictionary<string, object> data, Dictionary<string, object> status)
        {
            int owner = Ref(Component(data, "ActionComponent"), "ApplyId");
            var definition = rules.CreateStatus(classId, owner, Ref(Obj(status, "SourceInfo"), "Id"), id);
            definition.StackCount = Int(status, "StackedCount");
            if (Text(status, "ForbiddenType") != "None")
                throw new NotSupportedException("Bind the recorded status forbidden flag: " + Text(status, "ForbiddenType"));
            definition.ForbiddenType = 0;
            var ownerState = checkpoint.Units.Find(unit => unit.Id == owner);
            ownerState?.Statuses.Add(definition);
            var snapshot = FightBattleStatusViewState.Capture(definition, ownerState);
            var value = new FightBattleStatusViewEvent { OwnerId = owner, Kind = FightBattleStatusViewEventKind.Start, Status = snapshot };
            statuses.ApplyRecordedStatus(value);
            statusEvents.Add(id, value);
            StatusesStarted++;
        }

        public void Remove(int id)
        {
            if (casts.TryGetValue(id, out var cast)) { entities.EndRecordedCast(cast.Id); casts.Remove(id); }
            if (hits.TryGetValue(id, out var hit)) { entities.RemoveHit(hit); hits.Remove(id); }
            if (movements.TryGetValue(id, out var movement)) { entities.EndRecordedMovement(movement); movements.Remove(id); }
            if (damageIds.Remove(id)) damages.Remove(new EcEntityIdentifier(8, id));
            if (statusEvents.TryGetValue(id, out var status))
            {
                statuses.ApplyRecordedStatus(new FightBattleStatusViewEvent { OwnerId = status.OwnerId,
                    Kind = FightBattleStatusViewEventKind.End, Status = status.Status });
                statusEvents.Remove(id);
                checkpoint.Units.Find(unit => unit.Id == status.OwnerId)?.Statuses.RemoveAll(value => value.InstanceId == id);
            }
            var unit = checkpoint.Units.Find(value => value.Id == id);
            if (unit != null) { checkpoint.Units.Remove(unit); scene.Refresh(checkpoint); }
            raw.Remove(id);
        }

        public void UpdateResilience(int id, long value)
        {
            var state = checkpoint.Units.Find(unit => unit.Id == id);
            if (state == null) throw new InvalidOperationException("Recorded resilience owner is unavailable.");
            state.Resilience = value;
            scene.Refresh(checkpoint);
        }

        public void InvokeStatus(int id)
        {
            if (statusEvents.TryGetValue(id, out var status))
                statuses.ApplyRecordedStatus(new FightBattleStatusViewEvent { OwnerId = status.OwnerId,
                    Kind = FightBattleStatusViewEventKind.Invoke, Status = status.Status });
        }

        public void ApplySnapshot(IEnumerable<Dictionary<string, object>> snapshot)
        {
            var snapshotEntities = new List<Dictionary<string, object>>(snapshot);
            var present = new HashSet<int>();
            foreach (var data in snapshotEntities) present.Add(Ref(data, "Id"));
            // A fast-forward snapshot replaces transient entities as well as fighter facts.
            foreach (int id in new List<int>(raw.Keys))
                if (!present.Contains(id)) Remove(id);
            foreach (var data in snapshotEntities)
            {
                int id = Ref(data, "Id");
                var role = Component(data, "FightRoleFightComponent");
                if (!raw.ContainsKey(id)) { Add(data); continue; }
                raw[id] = data;
                if (role == null) continue;
                var state = checkpoint.Units.Find(value => value.Id == id);
                if (state == null) throw new InvalidOperationException("Snapshot fighter is unavailable: " + id);
                state.Hp = Long(role, "Hp"); state.MaxHp = state.LastMaxHp = Long(role, "LastMaxHp");
                var grid = Component(data, "GridTransformComponent");
                var point = Obj(grid, "MyPos");
                state.X = Int(point, "X"); state.Y = Int(point, "Y");
                state.Direction = DirectionIndex(Text(grid, "Direction")); state.FlipX = Bool(grid, "FlipX");
                var resilience = Component(data, "FightRoleResilienceComponent");
                state.Resilience = Long(resilience, "CurrentResilience");
                state.MaxResilience = Long(resilience, "MaxResilience");
            }
            scene.Refresh(checkpoint);
        }

        public void Tick(float deltaTime)
        {
            if (disposed) return;
            graphs.Tick(deltaTime);
            scene.Tick(deltaTime);
            cameraView.Refresh(checkpoint, FightBattlePhase.Play);
            statuses.AdvanceTimers(deltaTime); statuses.DispatchDue();
            graphs.LateTick();
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            statuses?.Dispose(); damages?.Dispose(); scene?.Dispose();
            graphs?.Dispose(); entities?.Dispose(); scope?.Dispose(); models?.Dispose(); soundScene?.Dispose();
            cameraView?.Dispose(); renderPipeline?.Dispose();
            if (damageCoordinates) UnityEngine.Object.Destroy(damageCoordinates);
        }

        public static Dictionary<string, object> Component(Dictionary<string, object> data, string name)
        {
            if (data == null || !data.TryGetValue("ComponentList", out var list)) return null;
            foreach (var value in (List<object>)list)
            {
                var item = (Dictionary<string, object>)value;
                if (Text(item, "$type") == "Common." + name + ", GameServer") return item;
            }
            return null;
        }
        private static Dictionary<string, object> Obj(IReadOnlyDictionary<string, object> data, string key)
            => data != null && data.TryGetValue(key, out var value) ? value as Dictionary<string, object> : null;
        private static string Text(IReadOnlyDictionary<string, object> data, string key)
            => data != null && data.TryGetValue(key, out var value) ? Convert.ToString(value, CultureInfo.InvariantCulture) : "";
        private static int Int(IReadOnlyDictionary<string, object> data, string key) => (int)Long(data, key);
        private static long Long(IReadOnlyDictionary<string, object> data, string key)
            => data != null && data.TryGetValue(key, out var value) ? Convert.ToInt64(value, CultureInfo.InvariantCulture) : 0;
        private static float Float(IReadOnlyDictionary<string, object> data, string key)
            => data != null && data.TryGetValue(key, out var value) ? Convert.ToSingle(value, CultureInfo.InvariantCulture) : 0;
        private static bool Bool(IReadOnlyDictionary<string, object> data, string key)
            => data != null && data.TryGetValue(key, out var value) && Convert.ToBoolean(value, CultureInfo.InvariantCulture);
        private static int Ref(IReadOnlyDictionary<string, object> data, string key) => Int(Obj(data, key), "EntityId");
        private static Vector3 Vec(IReadOnlyDictionary<string, object> data) => new Vector3(Float(data, "x"), Float(data, "y"), Float(data, "z"));
        private static T Parse<T>(string value) where T : struct => Enum.TryParse<T>(value, out var result)
            ? result : throw new FormatException("Unknown recorded " + typeof(T).Name + ": " + value);
        private static Direction ParseDirection(string value) => Parse<Direction>(value);
        private static int DirectionIndex(string value) => value == "Down" ? 0 : value == "Left" ? 1
            : value == "Up" ? 2 : value == "Right" ? 3 : throw new FormatException("Unknown recorded direction: " + value);
    }
}
