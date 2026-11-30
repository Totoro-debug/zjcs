using System;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipCompareRedDotItem : ProfessionRedDotItemBase
    {
        private long mScore1, mScore2;
        public Func<IEquipmentListItem, long> EquipScore { get; set; }

        public void SetCompareEquips(IEquipmentListItem equipData1, IEquipmentListItem equipData2)
        {
            mScore1 = EquipScore(equipData1);
            mScore2 = EquipScore(equipData2);
        }

        public override bool ShowRedDot() => mScore1 > mScore2;
    }
}
