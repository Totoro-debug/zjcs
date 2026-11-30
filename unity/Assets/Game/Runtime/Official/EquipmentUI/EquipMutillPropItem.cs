using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipMutillPropItem : UIBase
    {
        [SerializeField] private WorldStateSwitcher<EquipAttributeType> mItemStateSwitcher;
        [SerializeField] private ProfessionPlayerPropItem mNormalPlayerPropItem;
        [SerializeField] private EquipSpecialPropItem mSpecialPropItem;
        private PlayerEquipValueContext mPlayerEquipValueContext;
        private int mIndex;
        private bool mInstant, mIsMax;
        public IEquipmentPropertyServices Services { get; set; }

        protected override void OnEnableAndInited()
        {
            var prop = mPlayerEquipValueContext.EquipPropBase;
            if (prop == null)
            {
                mItemStateSwitcher.SetState(EquipAttributeType.None);
                mNormalPlayerPropItem.SetBgVisible(mIndex % 2 == 0);
                return;
            }
            mItemStateSwitcher.SetState(prop.AttributeType);
            if (prop.AttributeType == EquipAttributeType.Normal)
            {
                var context = mPlayerEquipValueContext.PlayerEquipPropContext;
                var value = Services.OtherProperty(mPlayerEquipValueContext);
                long next = mIsMax ? -1 : Services.OtherProperty(mPlayerEquipValueContext).Value;
                mNormalPlayerPropItem.Init(value.Type, value.Value, next, mInstant, null, context.IsRankMatch);
                mNormalPlayerPropItem.InitBlessPropBtn(context.EquipInfo.Rank, context.ServerRank,
                    value.Type, value.Value - value.BlessValue, value.RawBlessValue, context.EquipParam.BlessLevel > 0);
                mNormalPlayerPropItem.SetBgVisible(mIndex % 2 == 0);
            }
            else
            {
                mSpecialPropItem.Init(mPlayerEquipValueContext, SpecialPropSystemType.Equip);
                mSpecialPropItem.SetBgVisible(mIndex % 2 == 0);
            }
        }
        public void Init(PlayerEquipValueContext value, int index, bool instant, bool isMax)
        {
            InitWrapper(() => { mPlayerEquipValueContext = value; mIndex = index; mInstant = instant; mIsMax = isMax; });
        }
    }
}
