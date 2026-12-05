using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.PayRebate;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using PlayerAnimationAppearance = Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;
using TextKeyArgWrap = Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage.TextKeyArgWrap;

namespace Zjcs.Official.PayRebatePageUI
{
    // Selected native page. Account RPC/award/window boundaries are supplied by
    // the local profile owner; native fields, content and callback order remain.
    public sealed class PayRebateTakePanel : UIBase
    {
        [SerializeField] PlayerAnimationAppearance mPreviewAppearance;
        [SerializeField] Button mOpenRebateDetailBtn;
        [SerializeField] Button mOpenRebateFormulaBtn;
        [SerializeField] Button mClickShowExtraEquip;
        [SerializeField] Button mUnlockShowExtraEquip;
        [SerializeField] WorldMultiLanguageText mGainStarValueTxt;
        [SerializeField] WorldMultiLanguageText mCanGetVoucherTxt;
        [SerializeField] WorldMultiLanguageText mUnlockAwardTipTxt;
        [SerializeField] GameObject mLockAwardUIRoot;
        [SerializeField] GameObject mUnlockAwardUIRoot;
        [SerializeField] GameObject mAwardUIRoot;
        [SerializeField] List<TopUpRebateItem> mTopUpRebateItems;
        [SerializeField] CanvasGroup mCanvasGroup;
        [SerializeField] WorldMultiLanguageText mExtraEquipText;
        [SerializeField] Color mNormalExtraEquipTextColor;
        [SerializeField] Color mGrayExtraEquipTextColor;
        [SerializeField] Image mAwardEquipIconLock;
        [SerializeField] Image mAwardEquipIconUnlock;
        [SerializeField] Button mTakeButton;
        [SerializeField] WorldMultiLanguageText mRuleText;
        long mCurStarValue;
        GameObject mCurrentAwardWindow;
        IDisposable awards;
        IPayRebateTakeServices services;

        public void Bind(IPayRebateTakeServices value)
        {
            if (isActiveAndEnabled) throw new InvalidOperationException("Bind the inactive original rebate page before activation.");
            services = value ?? throw new ArgumentNullException(nameof(value));
            foreach (var preview in GetComponentsInChildren<FirstPayPreviewAppearance>(true)) preview.Bind(value);
        }

        public void Init()
        {
            if (services == null) throw new InvalidOperationException("The original rebate page requires its selected local player and windows.");
            InitWrapper(null);
        }

        protected override void Start()
        {
            base.Start();
            mOpenRebateDetailBtn.onClick.AddListener(OnOpenRebateDetailBtnClick);
            mOpenRebateFormulaBtn.onClick.AddListener(OnOpenRebateFormulaBtnClick);
            mClickShowExtraEquip.onClick.AddListener(OnClickShowExtraEquipItemPanel);
            mUnlockShowExtraEquip.onClick.AddListener(OnClickShowExtraEquipItemPanel);
            mTakeButton.onClick.AddListener(OnTakeBtnClick);
        }

        protected override void OnDestroy()
        {
            mOpenRebateDetailBtn.onClick.RemoveListener(OnOpenRebateDetailBtnClick);
            mOpenRebateFormulaBtn.onClick.RemoveListener(OnOpenRebateFormulaBtnClick);
            mClickShowExtraEquip.onClick.RemoveListener(OnClickShowExtraEquipItemPanel);
            mUnlockShowExtraEquip.onClick.RemoveListener(OnClickShowExtraEquipItemPanel);
            mTakeButton.onClick.RemoveListener(OnTakeBtnClick);
            base.OnDestroy();
        }

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            awards = services.SubscribeAwards(AwardHandler);
            services.WindowClosed += OnWindowClosed;
            services.Unavailable += OnUnavailable;
            services.RefreshSavedData();
            mCurStarValue = services.CashRechargeValue;
            SetRebateItemContent();
            RefreshAppearance(services.PlayerId, services.AppearanceData, services.Profession, services.Sex);
            RefreshRuleText();
            ShowPayInfo();
        }

        protected override void OnDisableAndInited()
        {
            awards?.Dispose(); awards = null;
            services.WindowClosed -= OnWindowClosed;
            services.Unavailable -= OnUnavailable;
            base.OnDisableAndInited();
        }

        void RefreshRuleText() => PayRebatePageContent.FormatRule(mRuleText,services);

        void ShowPayInfo()
        {
            mGainStarValueTxt.SetKey("{0}", mCurStarValue);
            int cumulative = TopUpRebateCalculator.GetCurrentVoucher(mCurStarValue, services.Currency, services.Bands);
            // Confirmed offline difference: the take page displays the unclaimed
            // voucher balance; formula/announcement continue to show cumulative.
            mCanGetVoucherTxt.SetKey("{0}", Math.Max(0L, cumulative - services.ClaimedVoucherValue));
            bool unlocked = mCurStarValue >= services.Bands[services.Bands.Count - 1].MinStarValue[services.Currency];
            mLockAwardUIRoot.SetActive(!unlocked);
            mUnlockAwardUIRoot.SetActive(unlocked);
            mExtraEquipText.Color = mNormalExtraEquipTextColor;
            int itemId = services.AppearanceItemId(services.Sex);
            Sprite icon = services.AppearanceIcon(itemId);
            if (icon) { mAwardEquipIconLock.sprite = icon; mAwardEquipIconUnlock.sprite = icon; }
            if (!unlocked) {
                mUnlockAwardTipTxt.SetKey("pay_rebate_appearance_not_unlock");
                mExtraEquipText.Color = mGrayExtraEquipTextColor;
            }
        }

        void SetRebateItemContent() => PayRebatePageContent.FillBands(services.Bands,services.Currency,mTopUpRebateItems);

        void RefreshAppearance(long playerId, AppearanceData playerAppearance, int profession, Sex sex) => PayRebatePageContent.RefreshPreview(mPreviewAppearance,services);

        void OnOpenRebateDetailBtnClick() => services.PopupVoucherRuleTable(this);
        void OnOpenRebateFormulaBtnClick() => services.PopupFormula(this, mCurStarValue);
        void OnClickShowExtraEquipItemPanel() => services.PopupAppearanceItem(this, services.AppearanceItemId(services.Sex));
        void OnTakeBtnClick() => services.PopupConfirmation(this);
        bool AwardHandler(PayRebateAward award)
        {
            mCurrentAwardWindow = services.PopupAward(this, award);
            return true;
        }
        void OnWindowClosed(GameObject window)
        {
            if (mCurrentAwardWindow == window) {
                mCurrentAwardWindow = null;
                services.Close(gameObject);
            }
        }
        void OnUnavailable() => services.Close(gameObject);
    }
}
