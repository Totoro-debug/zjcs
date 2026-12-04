using System;
using Zjcs.Official.EntityStoryOperations;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.EntityStoryOperations
{
    public sealed class NativeEntityStoryDataHub : IEntityStoryDataHub
    {
        private readonly NativeMap14SharedAssemblies shared;
        public object Original { get; }
        public NativeEntityStoryDataHub(NativeMap14SharedAssemblies shared, object player)
        {
            this.shared = shared ?? throw new ArgumentNullException(nameof(shared));
            if (player == null || !shared.CommonType("Player").IsInstanceOfType(player))
                throw new ArgumentException("Original local player required.", nameof(player));
            Original = Activator.CreateInstance(shared.CommonType("ICondition").GetNestedType("DataHub"), new[] { player });
        }
        public void SupplyMapClassId(int mapClassId)
        {
            var type = shared.CommonType("ConditionDataType");
            Original.GetType().GetMethod("Supply", new[] { type, typeof(long) }).Invoke(Original,
                new[] { Enum.Parse(type, "PlayerMapClassId"), (object)(long)mapClassId });
        }
    }
}
