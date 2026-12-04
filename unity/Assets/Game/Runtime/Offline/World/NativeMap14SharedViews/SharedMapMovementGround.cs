using System;
using UnityEngine;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeMap14SharedViews
{
    // Invoke the owning world's original coordinate and ground-mask methods.
    public sealed class SharedMapMovementGround : IMapMovementGround
    {
        private readonly NativeMap14SharedAssemblies assemblies;
        private readonly object original;
        public SharedMapMovementGround(NativeMap14SharedAssemblies assemblies, object original)
        {
            this.assemblies = assemblies ?? throw new ArgumentNullException(nameof(assemblies));
            this.original = original ?? throw new ArgumentNullException(nameof(original));
            if (!assemblies.CommonType("GridGroundComponent").IsInstanceOfType(original))
                throw new ArgumentException("The owning original grid-ground component is required.", nameof(original));
        }
        public Pos2d PosToGrid(Vector3 position)
        {
            var value = original.GetType().GetMethod("PosToGrid", new[] { typeof(Vector3) }).Invoke(original, new object[] { position });
            return new Pos2d((int)NativeMap14SharedPrefabs.Get(value, "X"), (int)NativeMap14SharedPrefabs.Get(value, "Y"));
        }
        public int GetGridMask(Pos2d grid)
        {
            var type = assemblies.CommonType("Pos2d");
            var value = Activator.CreateInstance(type, grid.X, grid.Y);
            return (int)original.GetType().GetMethod("GetGridMask", new[] { type }).Invoke(original, new[] { value });
        }
    }
}
