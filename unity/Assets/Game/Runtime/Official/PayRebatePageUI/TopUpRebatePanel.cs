using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.PayRebate;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using PlayerAnimationAppearance=Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;

namespace Zjcs.Official.PayRebatePageUI
{
    // Original introduction. The user-confirmed permanent local version keeps
    // its authored remaining-time node inactive and retains the async display.
    public sealed class TopUpRebatePanel:UIBase
    {
        [SerializeField] PlayerAnimationAppearance mPreviewAppearance;
        [SerializeField] Button mOpenRebateDetailBtn,mOpenRebateFormulaBtn,mClickShowExtraEquip,mUnlockShowExtraEquip;
        [SerializeField] WorldMultiLanguageText mGainStarValueTxt,mCanGetVoucherTxt,mUnlockAwardTipTxt;
        [SerializeField] GameObject mLockAwardUIRoot,mUnlockAwardUIRoot,mAwardUIRoot;
        [SerializeField] List<TopUpRebateItem> mTopUpRebateItems;
        [SerializeField] CanvasGroup mCanvasGroup;
        [SerializeField] WorldMultiLanguageText mExtraEquipText;
        [SerializeField] Color mNormalExtraEquipTextColor,mGrayExtraEquipTextColor;
        [SerializeField] Image mAwardEquipIconLock,mAwardEquipIconUnlock;
        [SerializeField] Button mShowPayDetailBtn;
        [SerializeField] WorldShowRemainTimeInfo mShowRemainTimeInfo;
        [SerializeField] WorldMultiLanguageText mRuleText;
        long mCurStarValue,mHistoryStarValue;
        int generation;
        IDisposable request;
        IPayRebateIntroductionServices services;

        public void Bind(IPayRebateIntroductionServices value)
        {
            if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original rebate introduction before activation.");
            services=value??throw new ArgumentNullException(nameof(value));
            foreach(var preview in GetComponentsInChildren<FirstPayPreviewAppearance>(true))preview.Bind(value);
            mShowRemainTimeInfo.gameObject.SetActive(false);
        }
        public void Init()
        {
            if(services==null)throw new InvalidOperationException("The original rebate introduction requires its actual profile and windows.");
            InitWrapper(null);mCanvasGroup.alpha=0f;
        }
        protected override void Start()
        {
            base.Start();
            mOpenRebateDetailBtn.onClick.AddListener(OnOpenRebateDetailBtnClick);
            mOpenRebateFormulaBtn.onClick.AddListener(OnOpenRebateFormulaBtnClick);
            mClickShowExtraEquip.onClick.AddListener(OnClickShowExtraEquipItemPanel);
            mUnlockShowExtraEquip.onClick.AddListener(OnClickShowExtraEquipItemPanel);
            mShowPayDetailBtn.onClick.AddListener(OnShowPayDetailBtnClick);
        }
        protected override void OnDestroy()
        {
            mOpenRebateDetailBtn.onClick.RemoveListener(OnOpenRebateDetailBtnClick);
            mOpenRebateFormulaBtn.onClick.RemoveListener(OnOpenRebateFormulaBtnClick);
            mClickShowExtraEquip.onClick.RemoveListener(OnClickShowExtraEquipItemPanel);
            mUnlockShowExtraEquip.onClick.RemoveListener(OnClickShowExtraEquipItemPanel);
            mShowPayDetailBtn.onClick.RemoveListener(OnShowPayDetailBtnClick);
            base.OnDestroy();
        }
        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();services.Unavailable+=OnUnavailable;
            PayRebatePageContent.FillBands(services.Bands,services.Currency,mTopUpRebateItems);
            PayRebatePageContent.RefreshPreview(mPreviewAppearance,services);
            PayRebatePageContent.FormatRule(mRuleText,services);
            int expected=++generation;
            request=services.ReadAccountStatistics((previous,current)=>{
                if(!this||!isActiveAndEnabled||generation!=expected)return;
                mCurStarValue=current;mHistoryStarValue=previous;OperateStarShow();mCanvasGroup.alpha=1f;
            });
        }
        protected override void OnDisableAndInited()
        {
            generation++;request?.Dispose();request=null;
            mPreviewAppearance.Clear();services.Unavailable-=OnUnavailable;
            base.OnDisableAndInited();
        }
        void OperateStarShow()
        {
            long total=mCurStarValue+mHistoryStarValue;
            mGainStarValueTxt.SetKey("{0}",total);
            mCanGetVoucherTxt.SetKey("{0}",TopUpRebateCalculator.GetCurrentVoucher(total,services.Currency,services.Bands));
            int minimum=services.Bands[services.Bands.Count-1].MinStarValue[services.Currency];
            bool unlocked=total>=minimum;
            mLockAwardUIRoot.SetActive(!unlocked);mUnlockAwardUIRoot.SetActive(unlocked);
            mExtraEquipText.Color=mNormalExtraEquipTextColor;
            Sprite icon=services.AppearanceIcon(services.AppearanceItemId(services.Sex));
            if(icon){mAwardEquipIconLock.sprite=icon;mAwardEquipIconUnlock.sprite=icon;}
            if(!unlocked){mUnlockAwardTipTxt.SetKey("pay_top_up_rebate_condition_get_award_tip",minimum-total);mExtraEquipText.Color=mGrayExtraEquipTextColor;}
        }
        void OnOpenRebateDetailBtnClick()=>services.PopupVoucherRuleTable(this);
        void OnOpenRebateFormulaBtnClick()=>services.PopupFormula(this,mCurStarValue+mHistoryStarValue);
        void OnClickShowExtraEquipItemPanel()=>services.PopupAppearanceItem(this,services.AppearanceItemId(services.Sex));
        void OnShowPayDetailBtnClick()
        {
            var rect=(RectTransform)mShowPayDetailBtn.transform;
            services.PopupPayDetail(this,mHistoryStarValue,mCurStarValue,rect.TransformPoint(new Vector3(0,rect.rect.size.y/2f,0)));
        }
        void OnUnavailable()=>services.Close(gameObject);
    }
}
