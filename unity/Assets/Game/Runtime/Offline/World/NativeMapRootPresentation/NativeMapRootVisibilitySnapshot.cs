using System;
using UnityEngine;
using Zjcs.Offline.World.MapGridVisibility;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14RootFog;

namespace Zjcs.Offline.World.NativeMapRootPresentation
{
    // The owning map supplies its existing committed/initial visibility bytes.
    // No new-game exploration policy is inferred by the native root binding.
    public static class NativeMapRootVisibilitySnapshot
    {
        public static void Restore(MainlineSharedWorld world, byte[] snapshot)
        {
            if (world == null) throw new ArgumentNullException(nameof(world));
            if (!world.IsLoaded || world.IsReady)
                throw new InvalidOperationException("Restore the original visibility snapshot after loading and before starting the map.");
            var size = new NativeMap14RootFogInputs(world.Assemblies, world.Root.Root).Ground.Info.Size;
            if (!OfflineMapGridVisibility.IsValidSnapshot(snapshot, size.X, size.Y))
                throw new ArgumentException("Map visibility snapshot is invalid or has different original ground dimensions.", nameof(snapshot));
            var original = world.Root.Root.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(world.Root.Root, new[] { world.Assemblies.CommonType("GridVisibilityAgentComponent") });
            if (original == null) throw new InvalidOperationException("Original root visibility component is absent.");
            original.GetType().GetField("ZipedData").SetValue(original, (byte[])snapshot.Clone());
            original.GetType().GetMethod("OnAfterDeserialize").Invoke(original, null);
            if ((int)NativeMap14SharedPrefabs.Get(original,"Width") != size.X || (int)NativeMap14SharedPrefabs.Get(original,"Height") != size.Y)
                throw new InvalidOperationException("Original visibility decoder returned different map dimensions.");
        }
    }
}
