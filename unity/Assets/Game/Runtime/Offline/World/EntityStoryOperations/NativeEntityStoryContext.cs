using System;
using System.Reflection;
using Zjcs.Official.EntityStoryOperations;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.EntityStoryOperations
{
    // Borrow the actual map/player and original parsers; no condition rule is
    // implemented here. Story graph playback remains with the owning host.
    public sealed class NativeEntityStoryContext : IEntityMapConditionContext, IEntityBehaviorParser, IEntityConditionParser
    {
        private readonly MainlineSharedWorld world;
        public object MainPlayer { get; }
        public int CurrentMapClassId => world.Data.MapClassId;
        public IEntityBehaviorParser MapEntityBehMatchInfoParser => this;
        public IEntityConditionParser ConditionInfoParser => this;
        public NativeEntityStoryContext(MainlineSharedWorld world, object player)
        {
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            if (player == null || !world.Assemblies.CommonType("Player").IsInstanceOfType(player))
                throw new ArgumentException("The owning original local player is required.", nameof(player));
            MainPlayer = player;
            NativeEntityStoryConfiguration.Load(world.Assemblies, world.Configuration.Manager);
        }
        public int ResolveLogicEntityId(EcEntityIdentifier id)
        {
            var manager = world.Assemblies.Shared.GetType("MeManager", true).GetProperty("Instance").GetValue(null);
            var mapData = NativeMap14SharedPrefabs.Get(manager, "MapData");
            var type = world.Assemblies.CommonType("EcEntityIdentifier");
            return (int)mapData.GetType().GetMethod("GetLoEntIdByEntId", new[] { type }).Invoke(mapData,
                new[] { Activator.CreateInstance(type, id.ContainerId, id.EntityId) });
        }
        public string GetEntityTag(ECViewEntityData entity)
        {
            if (!(entity is NativeMap14SharedViewEntity native)) throw new ArgumentException("Original shared entity required.", nameof(entity));
            return (string)world.Assemblies.CommonType("MapEntityExtra").GetMethod("GetEntityTag", BindingFlags.Public | BindingFlags.Static)
                .Invoke(null, new[] { native.Original });
        }
        public MapEntityBehaviorMatchInfo Get(int id)
        {
            var parser = world.Configuration.Manager.GetParser(world.Assemblies.CommonType("MapEntityBehMatchInfoParser"));
            var value = parser.GetType().GetMethod("Get", new[] { typeof(int) }).Invoke(parser, new object[] { id });
            return value == null ? null : new MapEntityBehaviorMatchInfo {
                Tag = (string)NativeMap14SharedPrefabs.Get(value, "Tag"),
                ConditionId = (int)NativeMap14SharedPrefabs.Get(value, "ConditionId") };
        }
        public IEntityMapCondition GetCondition(int id)
        {
            var parser = world.Configuration.Manager.GetParser(world.Assemblies.CommonType("ConditionInfoParser"));
            var value = parser.GetType().GetMethod("GetCondition", new[] { typeof(int) }).Invoke(parser, new object[] { id });
            return value == null ? null : new Condition(world.Assemblies, value);
        }
        public NativeEntityStoryDataHub CreateDataHub() => new NativeEntityStoryDataHub(world.Assemblies, MainPlayer);

        public void BindExtraData(NativeMap14SharedViewEntity view)
        {
            var original = view.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(view.Original, new object[] { world.Assemblies.CommonType("EntityExtraDataComponent") });
            if (original == null) return;
            var previous = view.GetComponent<IEntityStoryExtraData>();
            if (previous != null)
            {
                if (!(previous is Extra extra) || !ReferenceEquals(extra.Original, original))
                    throw new InvalidOperationException("Original story extra-data identity differs.");
                return;
            }
            view.BindAdditionalComponent<IEntityStoryExtraData>(new Extra(world.Assemblies, original));
        }
        private sealed class Condition : IEntityMapCondition
        {
            private readonly NativeMap14SharedAssemblies shared;
            private readonly object original;
            public Condition(NativeMap14SharedAssemblies shared, object original) { this.shared = shared; this.original = original; }
            public bool IsMet(object player)
            {
                var hub = new NativeEntityStoryDataHub(shared, player);
                return (bool)original.GetType().GetMethod("IsMet", new[] { hub.Original.GetType() }).Invoke(original, new[] { hub.Original });
            }
        }
        private sealed class Extra : IEntityStoryExtraData
        {
            private readonly NativeMap14SharedAssemblies shared;
            public object Original { get; }
            public Extra(NativeMap14SharedAssemblies shared, object original) { this.shared = shared; Original = original; }
            public bool TryGetShopLevelGroupId(out int value)
            {
                var type = shared.CommonType("EntityExtraDataType");
                var args = new[] { Enum.Parse(type, "ShopLevelGroupId"), (object)0 };
                bool result = (bool)Original.GetType().GetMethod("TryGetInt", new[] { type, typeof(int).MakeByRefType() }).Invoke(Original, args);
                value = (int)args[1]; return result;
            }
        }
    }
}
