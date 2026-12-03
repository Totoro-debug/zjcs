using System;
using System.Linq;
using UnityEngine;

namespace Zjcs.Official.World.NativeLabelUI
{
    [Serializable]
    public abstract class MainlineConfiguredRegionLabelData : MainlineRegionGridData
    {
        [Serializable] public sealed class Text { public string key, value; }
        [Serializable] public sealed class ColorValue { public int Key; public Color Value; }
        [Serializable] public sealed class ColorTheme { public int type; public ColorValue[] colors; }
        public int suppressUnlockRank;
        public int[] subRankToRank;
        public Text[] texts;
        public ColorTheme[] combatRatingColors;

        public int CalcRankSuppression(int mySubRank, int otherSubRank)
        {
            if (mySubRank < suppressUnlockRank) return 0;
            return subRankToRank[mySubRank] - subRankToRank[otherSubRank];
        }

        protected bool TryGetLevelColor(int type, int level, out Color color, string typeName)
        {
            color = default;
            var theme = combatRatingColors.SingleOrDefault(t => t.type == type);
            var item = theme?.colors.FirstOrDefault(c => c.Key == level);
            if (item == null) { Debug.LogError("Original CombatRatingConfig has no color for " + typeName + ":" + level); return false; }
            color = item.Value; return true;
        }
    }
}
