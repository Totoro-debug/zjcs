using UnityEngine;
using Zjcs.Offline.World.NativeLabelResources;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeMap13Labels;

namespace Zjcs.Presentation.World.NativeMap13
{
    public sealed class OfficialMap13NativeWorldView : MainlinePartitionWorldView
    {
        public static OfficialMap13NativeWorldView Create(Transform parent, Camera camera, IMap13NativeWorldState state) =>
            Mount<OfficialMap13NativeWorldView>(13, parent, view => view.Initialize(camera, state));

        private void Initialize(Camera camera, IMap13NativeWorldState state)
        {
            var assets = OfficialMap13NativeWorldAssets.Load();
            InitializePartition(13, camera, assets.Pipeline, assets.Terrain, assets.Scene, assets.Environment, assets.Labels,
                root =>
                {
                    var data = MainlineRegionGridData.Load<Map13LabelData>("Map13/Native/region-label-data", 13, "871_156598", 106);
                    BindWorld(root, assets.EnvironmentData, state, data, data.ReadRegions(data.regions, row => row.ClassId, row => row.Region),
                        () => new MainlineMapLabelContext(data, state, GroundRoot,
                            Resources.Load<CombatRatingConfig>("Map13/Native/combat-rating-config"), assets.Font,
                            new LocalLanguageFiles(Application.streamingAssetsPath)), progressBeforeActivation: false);
                });
        }
    }
}
