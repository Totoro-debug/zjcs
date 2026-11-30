using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipSpecialPropItem : UIBase
    {
        [SerializeField] private WorldStateSwitcher<bool> mEffectStateSwitcher;
        [SerializeField] private WorldMultiLanguageText mPropDesc;
        [SerializeField] private HyperLinkClickListener mHyperLinkClickListener;
        [SerializeField] private Image myBg;
        [SerializeField] private ProfessionBlessPropBtn mPropBtn;
        private PlayerEquipValueContext mPlayerEquipValueContext;
        private string mFormatStr;
        private PropState mState;
        private SpecialPropSystemType mEquipPropType;
        private string mRawDesc, mMultipleBlessDesc;
        public IEquipmentPropertyServices Services { get; set; }
        public int ServerRank => Context == null ? 0 : Context.ServerRank;
        public int EquipRank => Context == null ? 0 : Context.EquipInfo.Rank;
        public int BlessLevel => Context == null ? 0 : Context.EquipParam.BlessLevel;
        public IEquipmentIconItem EquipItemData => Context?.EquipItemData;
        private PlayerEquipPropContext Context => mPlayerEquipValueContext.PlayerEquipPropContext;

        public void Init(PlayerEquipValueContext value, SpecialPropSystemType system, string formatStr = "{0}")
        {
            InitWrapper(() =>
            {
                mPlayerEquipValueContext = value;
                mFormatStr = formatStr;
                mEquipPropType = system;
                mState = GetEquipPropState(value, system);
            });
        }
        protected override void OnEnableAndInited()
        {
            bool gray = mState == PropState.Mutex || mState == PropState.UnAcitve;
            mEffectStateSwitcher.SetState(!gray);
            // PropConfigUtils and the link-parameter builder belong to the
            // common property/language service, not a second equipment formula.
            var description = Services.SpecialDescription(mPlayerEquipValueContext, mEquipPropType, mState, mFormatStr);
            mHyperLinkClickListener.SetProvider(description.Links);
            mPropDesc.SetKey(mFormatStr, description.Description);
            mRawDesc = description.RawDescription;
            mMultipleBlessDesc = description.MultipleBlessDescription;
            InitPropBtn();
        }
        protected override void OnDisableAndInited()
        { mRawDesc = null; base.OnDisableAndInited(); }
        public void SetBgVisible(bool visible) { if (myBg) myBg.enabled = visible; }
        public void InitPropBtn()
        {
            if (!mPropBtn) return;
            string description = string.IsNullOrEmpty(mMultipleBlessDesc) ? mRawDesc : mMultipleBlessDesc;
            if (mEquipPropType == SpecialPropSystemType.Suit)
            {
                if (Context != null && !Context.IsRankMatch) mPropBtn.Init(EquipRank, description, false);
                else if (mState != PropState.UnAcitve) mPropBtn.Init(EquipRank, description, true);
            }
            else if (mState != PropState.NoBless)
            {
                if (mState == PropState.Mutex) mPropBtn.Init(EquipRank, description, false, "ui_prop_mutex_desc");
                else mPropBtn.Init(EquipRank, description, mState == PropState.Effect);
            }
        }
        public static PropState GetEquipPropState(PlayerEquipValueContext value, SpecialPropSystemType system)
            => system == SpecialPropSystemType.Suit ? GetEquipSuitPropState(value) : GetEquipPropState(value);
        public static PropState GetEquipPropState(PlayerEquipValueContext value)
        {
            var context = value.PlayerEquipPropContext;
            if (context == null) return PropState.Effect;
            if (!context.IgnoreMutex && !context.EffectSpecialPropIdList.Contains(value.EquipPropBase.PropId))
                return PropState.Mutex;
            if (context.EquipParam.BlessLevel <= 0) return PropState.NoBless;
            return context.IsBless ? PropState.Effect : PropState.UnEffect;
        }
        public static PropState GetEquipSuitPropState(PlayerEquipValueContext value)
        {
            if (!value.IsActive) return PropState.UnAcitve;
            return value.PlayerEquipPropContext.IsRankMatch ? PropState.Effect : PropState.UnEffect;
        }
    }
}
