using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeMap12Labels;

namespace Zjcs.Presentation.World.NativeMap12
{
    public sealed class OfficialMap12NativeWorldView : MainlinePartitionWorldView
    {
        public static OfficialMap12NativeWorldView Create(Transform parent, Camera camera, IMap12NativeWorldState state) =>
            Mount<OfficialMap12NativeWorldView>(12, parent, view => view.Initialize(camera, state));

        private void Initialize(Camera camera, IMap12NativeWorldState state)
        {
            var assets = OfficialMap12NativeWorldAssets.Load();
            InitializePartition(12, camera, assets.Pipeline, assets.Terrain, assets.Scene, assets.Environment, assets.Labels,
                root =>
                {
                    var data = MainlineRegionGridData.Load<Map12LabelData>("Map12/Native/region-label-data", 12, "871_156598", 99);
                    BindWorld(root, assets.EnvironmentData, state, data, data.ReadRegions(data.regions, row => row.ClassId, row => row.Region),
                        () => new Map12WorldLabels(state, data, assets.Font), progressBeforeActivation: false,
                        bindRootLabels: false);
                    gameObject.AddComponent<OfficialMap12WaterView>().Initialize(root);
                });
        }
    }
}
