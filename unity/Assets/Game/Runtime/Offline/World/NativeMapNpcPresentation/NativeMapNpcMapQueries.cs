using System;
using UnityEngine;
using Zjcs.Official.MapDisplays;
using Zjcs.Official.World.Map13Entities;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Pos2d = Zjcs.Official.World.NativeTerrain.Common.Pos2d;

namespace Zjcs.Offline.World.NativeMapNpcPresentation
{
    // Original map queries using the owning world's current parser registry.
    public sealed class NativeMapNpcMapQueries : IMapDisplayQueries, IMapDisplayPosition, IMapDisplayRoot
    {
        private readonly MainlineSharedWorld world;
        private readonly Func<bool> destroying, forbidLowMemory;
        public Transform MapRoot { get; }
        public EntityMapDisplayInfoParser Selector { get; }
        public NativeMapNpcMapQueries(MainlineSharedWorld world, Transform mapRoot, NativeMapNpcResources resources,
            Func<bool> destroying, Func<bool> forbidLowMemory)
        {
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            MapRoot = mapRoot ? mapRoot : throw new ArgumentNullException(nameof(mapRoot));
            if (resources == null) throw new ArgumentNullException(nameof(resources));
            this.destroying = destroying ?? throw new ArgumentNullException(nameof(destroying));
            this.forbidLowMemory = forbidLowMemory ?? throw new ArgumentNullException(nameof(forbidLowMemory));
            resources.LoadMapConfiguration(world.Assemblies, world.Configuration.Manager); Selector = resources.Selector;
        }
        public int CurrentMapClassId => world.Data.MapClassId;
        public bool Destroying => destroying();
        public bool IsMapForbidLowMemoryDeal() => forbidLowMemory();
        private object Parser(string name) => world.Configuration.Manager.GetParser(world.Assemblies.CommonType(name));
        public int GetMapGroupId(int mapClassId)
        {
            var parser = Parser("MapInfoParser");
            var value = parser.GetType().GetMethod("Get", new[] { typeof(int) }).Invoke(parser, new object[] { mapClassId });
            return (int)NativeMap14SharedPrefabs.Get(value, "MapGroupId");
        }
        public string GetAreaTag(int mapClassId, int areaId)
        {
            var parser = Parser("MapAreaInfoParser");
            var value = parser.GetType().GetMethod("Get", new[] { typeof(int), typeof(int) }).Invoke(parser, new object[] { mapClassId, areaId });
            return (string)NativeMap14SharedPrefabs.Get(value, "AreaTag");
        }
        public int QueryArea(Pos2d position) => (int)world.Root.AreaAgent.GetType().GetMethod("GridToArea")
            .Invoke(world.Root.AreaAgent, new[] { Position(position) });
        public GroundType GetGridGroundType(Pos2d position)
        {
            var info = NativeMap14SharedPrefabs.Get(world.Root.Ground, "Info");
            return (GroundType)Convert.ToInt32(info.GetType().GetMethod("GetGridGroundType").Invoke(info, new[] { Position(position) }));
        }
        private object Position(Pos2d position) => Activator.CreateInstance(world.Assemblies.CommonType("Pos2d"), position.X, position.Y);
    }
}
