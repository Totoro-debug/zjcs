using System;
using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap12Labels
{
    [Serializable]
    public sealed class Map12LabelData : MainlineConfiguredRegionLabelData
    {
        public MapRegionInfo[] regions;
        public bool TryGetLevelColor(CombatRateingColorType type, int level, out Color color)
            => TryGetLevelColor((int)type, level, out color, type.ToString());
    }
}
