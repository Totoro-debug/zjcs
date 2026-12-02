using System;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World.NativeMap13;
using Zjcs.Offline.World.NativeMap14SharedEntities;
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
                    var data = ReadLabels();
                    var environment = new MainlineWorldEnvironment(GroundRoot, shared.EnvironmentData, data, state);
                    var labels = new MainlineWorldLabels(data, state, shared.Font);
                    BindWorld(root, environment, environment.Refresh, labels, labels.Bind, labels.Refresh,
                        bindRootLabels: true);
                });
        }

        private static Map14LabelData ReadLabels()
        {
            var labelsData = JsonUtility.FromJson<Map14LabelData>(
                Resources.Load<TextAsset>("Map14/Native/region-label-data")?.text);
            if (labelsData == null || labelsData.manifest != "871_156598" || labelsData.regions == null
                || labelsData.regions.Length != 111)
                throw new InvalidOperationException("Official Map14 region label data is not bound.");
            if (labelsData.width <= 0 || labelsData.height <= 0 || labelsData.origin == null
                || labelsData.origin.Length != 3 || labelsData.regionGrid == null
                || labelsData.regionGrid.Length != labelsData.width * labelsData.height
                || labelsData.maxProgress == null || labelsData.maxProgress.Length != labelsData.regions.Length
                || labelsData.regions.Any(region => region == null || region.ClassId != 14
                    || region.Region < 0 || region.Region >= labelsData.regions.Length)
                || labelsData.regions.Select(region => region.Region).Distinct().Count() != labelsData.regions.Length)
                throw new InvalidDataException("Original Map14 region labels are malformed or not index-aligned.");

            return labelsData;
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
