using UnityEngine;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipSuitPropItem : MonoBehaviour
    {
        private enum PropState { NoActiveAndMatch, ActiveAndMatch, ActiveDisMatch, NoActiveDisMatch }
        [SerializeField] private WorldStateSwitcher<PropState> mStateSwitcher;
        [SerializeField] private WorldMultiLanguageText mDes, mProp, mValue;
        [SerializeField] private EquipSpecialPropItem mSpecialPropItem;
        [SerializeField] private WorldStateSwitcher<bool> mIsNormalPropState;

        public void InitItem(bool isActive, int suitEquipCount, EquipmentPropBase prop,
            bool isRankMatch, PlayerEquipPropContext context)
        {
            mIsNormalPropState.SetState(prop.AttributeType == EquipAttributeType.Normal);
            mDes.SetKey("equip_suit_des_" + suitEquipCount);
            mSpecialPropItem.Init(new PlayerEquipValueContext(prop, context, isActive), SpecialPropSystemType.Suit);
            mStateSwitcher.SetState(!isRankMatch
                ? (isActive ? PropState.ActiveDisMatch : PropState.NoActiveDisMatch)
                : (isActive ? PropState.ActiveAndMatch : PropState.NoActiveAndMatch));
        }
    }
}
