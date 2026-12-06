using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using static Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts;

namespace Zjcs.Offline.World.MapTracking
{
    public sealed class SharedMapTrackingWorld : ITrackingMapWorld, IDisposable
    {
        readonly MainlineSharedWorld world;
        readonly SharedMapTrackingFacts facts;
        readonly Func<Pos2d> playerGrid;
        readonly Func<Vector3> playerPos;
        readonly Func<Pos2d, Vector3> toWorld;
        readonly Func<int, List<Pos2d>> regionPositions;
        readonly Func<int, int, int, Pos2d> itemCenter;
        readonly Dictionary<EcEntityIdentifier, object> entities = new Dictionary<EcEntityIdentifier, object>();
        readonly List<IDisposable> subscriptions = new List<IDisposable>();
        readonly Dictionary<EcEntityIdentifier, List<IDisposable>> entitySubscriptions = new Dictionary<EcEntityIdentifier, List<IDisposable>>();
        public MiniMapResourcePointManager ResourcePoints { get; }
        public ITrackingPanelPlayer Player { get; }
        public ITrackingFacts Facts => facts;
        public HashSet<int> ItemDirectionTriggerTypes { get; }
        public Pos2d PlayerGrid => playerGrid();
        public Vector3 WorldPos => playerPos();
        public Vector3 GridToPos(Pos2d grid) => toWorld(grid);
        public List<Pos2d> RegionPositions(int area) => regionPositions(area);
        public Pos2d ItemRegionCenter(int area, int map, int item) => itemCenter(area, map, item);
        public event Action<TrackingWorldEntity> EntityAdded, EntityRemoved, EntityDestroyed, StageInteracted;
        public event Action Changed;
        public event Action<TrackingWorldEntity> EntityStarted;
        public event Action<TrackingWorldEntity, EcEntityIdentifier> EntityReplaced;
        public IEnumerable<TrackingWorldEntity> Entities => entities.Values.Select(Wrap);
        public SharedMapTrackingWorld(MainlineSharedWorld world, SharedMapTrackingFacts facts,
            ITrackingPanelPlayer player, MiniMapResourcePointManager resources, Func<Pos2d> playerGrid,
            Func<Vector3> playerPos, Func<Pos2d, Vector3> toWorld, Func<int, List<Pos2d>> regionPositions,
            Func<int, int, int, Pos2d> itemCenter)
        {
            this.world = world; this.facts = facts; Player = player; ResourcePoints = resources;
            this.playerGrid = playerGrid; this.playerPos = playerPos; this.toWorld = toWorld;
            this.regionPositions = regionPositions; this.itemCenter = itemCenter;
            ItemDirectionTriggerTypes = new HashSet<int>(((IEnumerable)Get(world.Configuration.Settings,
                "MapItemDirectionGuiderTriggerItemTypes")).Cast<object>().Select(Convert.ToInt32));
            foreach (DictionaryEntry pair in (IDictionary)Get(world.Root.Container, "EntityDict")) Remember(pair.Value);
            Subscribe("AddEntity", args => { var value = Remember(args[0]); EntityAdded?.Invoke(value); Changed?.Invoke(); });
            Subscribe("StartEntity", args => EntityStarted?.Invoke(Wrap(args[0])));
            Subscribe("RemoveEntity", args => { var value = Wrap(args[0]); EntityRemoved?.Invoke(value); Forget(value.Id); Changed?.Invoke(); });
            Subscribe("DestroyEntity", args => { var value = Wrap(args[0]); EntityDestroyed?.Invoke(value); Forget(value.Id); Changed?.Invoke(); });
            Subscribe("ReplaceEntity", args => {
                var previous = Identifier(args[1]); Forget(previous);
                var current = Remember(args[0]); EntityReplaced?.Invoke(current, previous); Changed?.Invoke();
            });
        }
        public void NotifyStageInteracted(int placement)
        {
            var target = entities.Values.FirstOrDefault(entity => world.GetPlacementId(Get(entity, "Id")) == placement);
            if (target != null) StageInteracted?.Invoke(Wrap(target));
        }
        void Subscribe(string name, Action<object[]> callback) => subscriptions.Add(new NativeMap14SharedEventSubscription(
            Get(world.Root.Container, name + "Event"), world.Assemblies.CommonType("IEcContainer" + name + "EventReceiver"), callback));
        TrackingWorldEntity Remember(object entity)
        {
            EnsureStageMonsters(entity);
            var value = Wrap(entity);
            Forget(value.Id); entities[value.Id] = entity;
            var listeners = new List<IDisposable>(); entitySubscriptions.Add(value.Id, listeners);
            void Listen(object owner, string dispatcher, string receiver) => listeners.Add(new NativeMap14SharedEventSubscription(
                Get(owner, dispatcher), world.Assemblies.CommonType(receiver), _ => Changed?.Invoke()));
            Listen(entity, "EndEvent", "IEcEntityEndEventReceiver");
            var stage = facts.Component(entity, "WorldStageComponent");
            if (stage != null) Listen(stage, "StateUpdateEvent", "IEcEntityWorldStageComponentStateUpdateEventReceiver");
            return value;
        }
        void EnsureStageMonsters(object entity)
        {
            var beh = facts.Component(entity, "StageBehStageComponent");
            if (beh == null) return;
            var list = Get(beh, "MonsterDataList") as IList;
            var ids = Get(beh, "StageIds") as IList;
            if (list == null || list.Count > 0 || ids == null || ids.Count == 0) return;
            var parser = facts.Parser("StageInfo");
            var getStage = parser.GetType().GetMethod("Get",
                BindingFlags.Instance | BindingFlags.Public | BindingFlags.DeclaredOnly,
                null, new[] { typeof(int) }, null);
            var dataType = world.Assemblies.CommonType("StageBehStageMonsterData");
            var monstersField = dataType.GetField("Monsters");
            foreach (int stageId in ids)
            {
                var info = stageId > 0 ? getStage.Invoke(parser, new object[] { stageId }) : null;
                var monsters = info != null ? Get(info, "Monsters") : null;
                var entry = Activator.CreateInstance(dataType);
                monstersField.SetValue(entry, monsters ?? Activator.CreateInstance(monstersField.FieldType));
                list.Add(entry);
            }
        }
        void Forget(EcEntityIdentifier id)
        {
            if (entitySubscriptions.TryGetValue(id, out var listeners))
            {
                foreach (var listener in listeners) listener.Dispose();
                entitySubscriptions.Remove(id);
            }
            entities.Remove(id);
        }
        TrackingWorldEntity Wrap(object entity)
        {
            object id = Get(entity, "Id");
            var grid = Get(entity, "GridTransform");
            var offsets = grid == null ? new List<Pos2d>()
                : ((IEnumerable)Call(Get(grid, "Info"), "GetBodyRange")).Cast<object>().Select(Grid).ToList();
            object root = Get(world.Root.Container, "RootEntity");
            var area = facts.Component(root, "AreaAgentComponent");
            var position = grid == null ? Pos2d.Zero : Grid(Get(grid, "Pos"));
            return new TrackingWorldEntity { Native = entity, ClassId = (int)Get(entity, "ClassId"), Id = Identifier(id), PlacementId = world.GetPlacementId(id),
                Grid = position, BodyOffsets = offsets,
                Area = grid == null ? -1 : (int)Call(area, "GridToArea", Get(grid, "Pos")) };
        }
        public TrackingWorldEntity FindEntity(EcEntityIdentifier id) => entities.TryGetValue(id, out var value) ? Wrap(value) : null;
        public TrackingWorldEntity FindPlacement(int placement) => entities.Values.Select(Wrap).FirstOrDefault(entity => entity.PlacementId == placement);
        public bool IsNormalMonster(int id) => Convert.ToInt32(Get(Call(facts.Parser("MonsterInfo"), "Get", id), "MonsterType")) == 1;
        public bool TryMonsterEntities(int id, out IEnumerable<TrackingWorldEntity> result)
        {
            var monsterType = Get(Call(facts.Parser("MonsterInfo"), "Get", id), "MonsterType");
            object type = world.Assemblies.CommonType("EnumExt").GetMethod("ToMapEntityWorldStageType").Invoke(null, new[] { monsterType });
            var found = new List<TrackingWorldEntity>();
            foreach (object entity in entities.Values)
            {
                object stage = facts.Component(entity, "WorldStageComponent");
                if (stage != null && Get(Get(stage, "Info"), "StageWorldType").Equals(type)) found.Add(Wrap(entity));
            }
            result = found;
            return found.Count > 0;
        }
        public void InvalidTarget(MapBasePosListGuiderData data) => Debug.LogError("地图追踪目标无效: " + data.MapClassId);
        public static EcEntityIdentifier Identifier(object id) => new EcEntityIdentifier((long)Get(id, "ContainerId"), (int)Get(id, "EntityId"));
        public void Dispose()
        {
            foreach (var subscription in subscriptions) subscription.Dispose(); subscriptions.Clear(); entities.Clear();
            foreach (var listeners in entitySubscriptions.Values) foreach (var listener in listeners) listener.Dispose();
            entitySubscriptions.Clear();
            EntityAdded = EntityRemoved = EntityDestroyed = StageInteracted = null; Changed = null;
            EntityStarted = null;
            EntityReplaced = null;
        }
    }
}
