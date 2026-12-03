using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap14Labels
{
    [Serializable]
    public sealed class Map14LabelData : MainlineRegionGridData
    {
        [Serializable] public sealed class Text { public string key, value; }
        [Serializable] public sealed class ColorValue { public int Key; public Color Value; }
        [Serializable] public sealed class ColorTheme { public int type; public ColorValue[] colors; }
        public int suppressUnlockRank;
        public int[] subRankToRank;
        public MapRegionInfo[] regions;
        public Text[] texts;
        public ColorTheme[] combatRatingColors;
        public int CalcRankSuppression(int mySubRank, int otherSubRank)
        {
            if (mySubRank < suppressUnlockRank) return 0;
            return subRankToRank[mySubRank] - subRankToRank[otherSubRank];
        }
        public bool TryGetLevelColor(CombatRateingColorType type, int level, out Color color)
        {
            color = default;
            var theme = combatRatingColors.SingleOrDefault(t => t.type == (int)type);
            var item = theme?.colors.FirstOrDefault(c => c.Key == level);
            if (item == null) { Debug.LogError("Original CombatRatingConfig has no color for " + type + ":" + level); return false; }
            color = item.Value; return true;
        }
    }
}
