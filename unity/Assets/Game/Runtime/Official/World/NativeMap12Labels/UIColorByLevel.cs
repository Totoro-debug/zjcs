// Original Map12 component identity; color application uses the common template.
using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap12Labels
{
    public class UIColorByLevel : RegionLevelColor
    {
        public IMap12LabelServices Services { get; set; }
        [Header("颜色类型"), SerializeField] private CombatRateingColorType mCombatRateColorType;

        protected override Color GetLevelColor(int level)
        {
            Services.TryGetLevelColor(mCombatRateColorType, level, out var color);
            return color;
        }
    }
}
