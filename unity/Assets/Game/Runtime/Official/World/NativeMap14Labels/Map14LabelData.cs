using System;
using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap14Labels
{
    [Serializable]
    public sealed class Map14LabelData : MainlineConfiguredRegionLabelData
    {
        public MapRegionInfo[] regions;
        public bool TryGetLevelColor(CombatRateingColorType type, int level, out Color color)
            => TryGetLevelColor((int)type, level, out color, type.ToString());
    }
}
