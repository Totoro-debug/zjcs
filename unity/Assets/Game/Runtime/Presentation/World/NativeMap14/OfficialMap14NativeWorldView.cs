using System;
using UnityEngine;
using Zjcs.Offline.World.NativeMap13;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeMap14Labels;
using Zjcs.Presentation.World.NativeMap12;

namespace Zjcs.Presentation.World.NativeMap14
{
    public interface IMap14NativeWorldState : IMainlineWorldGroundState
    {
    }

    public sealed class OfficialMap14NativeWorldView : MainlinePartitionWorldView
    {
        public NativeMap14SharedRoot SharedRoot => sharedWorld?.Root;

        private MainlineSharedWorld sharedWorld;

        public static OfficialMap14NativeWorldView Create(Transform parent, Camera camera, IMainlineWorldGroundState state,
            MainlineSharedWorld world)
        {
            if (world == null || !world.IsReady || world.Data?.MapClassId != 14)
                throw new ArgumentException("The terrain must borrow its ready original Map14 world.", nameof(world));
            if (camera == null || state == null)
                throw new ArgumentNullException(camera == null ? nameof(camera) : nameof(state));
            return Mount<OfficialMap14NativeWorldView>(14, parent, view =>
            {
                view.sharedWorld = world;
                view.Initialize(camera, state);
            });
        }

        private void Initialize(Camera camera, IMainlineWorldGroundState state)
        {
            var shared = OfficialMap12NativeWorldAssets.Load();
            var terrain = LoadCatalog("native-terrain-catalog", 241);
            var scene = LoadCatalog("native-scene-catalog", 242);
            var environmentCatalog = LoadCatalog("native-environment-scene-catalog", 389);
            var labelCatalog = LoadCatalog("native-region-labels-catalog", 97);
            InitializePartition(14, camera, shared.Pipeline, terrain, scene, environmentCatalog, labelCatalog,
                root =>
                {
                    var data = MainlineRegionGridData.Load<Map14LabelData>("Map14/Native/region-label-data", 14, "871_156598", 111);
                    BindWorld(root, shared.EnvironmentData, state, data, data.ReadRegions(data.regions, row => row.ClassId, row => row.Region),
                        () => new MainlineWorldLabels(data, state, shared.Font), progressBeforeActivation: true);
                });
        }

        private static NativeMap13AssetCatalog LoadCatalog(string name, int expectedCount)
        {
            NativeMap13AssetCatalog value = Resources.Load<NativeMap13AssetCatalog>("Map14/Native/" + name);
            if (value == null || value.Bindings == null || value.Bindings.Length != expectedCount)
                throw new InvalidOperationException("Original Map14 native resource directory is incomplete: " + name);
            return value;
        }

        // The scene owner retains the official shared world while terrain and minimap borrow it.
        protected override void ReleaseMap() => sharedWorld = null;
    }
}
