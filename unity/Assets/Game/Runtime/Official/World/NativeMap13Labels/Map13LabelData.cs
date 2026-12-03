using System;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap13Labels
{
    [Serializable]
    public sealed class Map13LabelData : MainlineRegionGridData
    {
        public SubRank suppressUnlockRank;
        public MapRegionInfo[] regions;

        public int CalcRankSuppression(SubRank mySubRank, SubRank otherSubRank)
        {
            if (mySubRank < suppressUnlockRank) return 0;
            return (int)Map13LabelFormula.ToRank(mySubRank) - (int)Map13LabelFormula.ToRank(otherSubRank);
        }
    }
}
