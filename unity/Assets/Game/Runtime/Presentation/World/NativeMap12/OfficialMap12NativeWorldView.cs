using UnityEngine;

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
                    var environment = new Map12WorldEnvironment(GroundRoot, assets.EnvironmentData, state);
                    var labels = new Map12WorldLabels(state, environment, assets.Font);
                    BindWorld(root, environment, environment.Refresh, labels, labels.Bind, labels.Refresh,
                        bindRootLabels: false);
                    gameObject.AddComponent<OfficialMap12WaterView>().Initialize(root);
                });
        }
    }
}
