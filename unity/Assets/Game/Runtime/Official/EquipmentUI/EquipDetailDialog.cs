using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    // Original native equipment detail. The provider/math/resource/window
    // boundaries are shared with formal equipment, never a tutorial replica.
    public sealed class EquipDetailDialog : UIBase, IItemDetailDialog
    {
        public enum ScoreType { CombatRating, EvaluteScore }
        public enum BlessState { BlessEffect, BlessNotEffect, Normal }
        public ItemDetailDialog ItemDetailDialog;
        public WorldMultiLanguageText LevelText, BlessLevelText, EvaluateScoreText;
        public GameObject QualityStarIcon, ScoreContent;
        public WorldMultiLanguageText ScoreText;
        public ProfessionBlessPropBtn ScorePropBtn;
        public EquipPropPanel EquipPropPanel;
        public EquipLockUI EquipLockUI;
        public Button PromoteBtn;
        public WorldStateSwitcher<bool> ShowPromateStateSwitcher;
        public Quality ShowQualityStarQulity = Quality.Gold;
        public WorldMultiLanguageText MiracleLevelRangeText;
        public HyperLinkClickListener EquipMiracleClickListener;
        public Component ShareItemBtn, BlessLevelRuleBtn, SlotBlessLevelRuleBtn;
        public WorldStateSwitcher<bool> SlotHasBlessStateSwitcher;
        public WorldStateSwitcher<ScoreType> ScoreStateSwitcher;
        public WorldStateSwitcher<BlessState> EquipBlessStateSwitcher;
        public WorldStateSwitcher<bool> EquipIsInPurifyStateSwitcher;
        public BlessLevelTextViewChanger EquipBlessViewStateSwitcher;
        public WorldStateSwitcher<bool> IsPreviewStateSwitcher;
        public GameObject AppearanceIconGo;
        public WorldStateSwitcher<bool> AppearanceIconOwnedSwitcher;
        public Button AppearanceIconOwnedBtn, AppearanceIconNotOwnedBtn;
        [SerializeField] private Vector2 mAppearanceTipPivot = new Vector2(.5f, .5f);
        [SerializeField] private Vector2 mAppearanceTipExtraOffset;
        private EquipmentDetailInfo mEquipInfo;
        private IEquipPropDataProvider mEquipPropDataProvider;
        private PlayerEquipPropContext mPlayerEquipPropContext;
        private bool mIsMySelf, mIsCompareMySelf, mIsSlotBlessing, mIsPreview, mIsCompare, mIsPutOn, mShowSlotGems;
        private BlessState mEquipBlessState;
        public IEquipmentIconItem mItemData { get; private set; }
        public IEquipmentDetailServices Services { get; set; }
        private EquipmentParam Param => mPlayerEquipPropContext.EquipParam;
        private int ItemId => mEquipInfo.ClassId;

        private void Awake()
        {
            if (EquipMiracleClickListener) EquipMiracleClickListener.SetHandler(Services.EntryHandler(50001));
            if (PromoteBtn) PromoteBtn.onClick.AddListener(OnPromoteBtnClick);
            if (AppearanceIconOwnedBtn) AppearanceIconOwnedBtn.onClick.AddListener(OnClickAppearanceIcon);
            if (AppearanceIconNotOwnedBtn) AppearanceIconNotOwnedBtn.onClick.AddListener(OnClickAppearanceIcon);
        }
        public void Init(IProfessionItemData item, long requireCount = 0)
            => Init(false, (IEquipmentIconItem)item, requireCount);
        public void Init(IEquipmentIconItem item, IEquipPropDataProvider provider)
            => Init(false, item, 0, provider);
        public void Init(int itemId, long requireCount = 0)
        {
            mItemData = null;
            mEquipInfo = Services.EquipInfo(itemId);
            InitData(Services.MainPlayerProvider, itemId, Services.PreviewParam(mEquipInfo), false,
                Services.PlanesRank, 0, true);
            RefreshUI(0, 0);
            SetCantOperateState();
        }
        public void Init(bool isMyself, IEquipmentIconItem item, long requireCount = 0,
            IEquipPropDataProvider provider = null, bool isCompare = false,
            bool isCompareMyself = false, bool showSlotGems = false)
        {
            bool own = item.PlayerId == Services.Player.Id;
            mItemData = item;
            provider = provider ?? Services.MainPlayerProvider;
            bool putOn = provider.IsPutOnEquip(item.ItemIndex);
            InitData(provider, item.Id, Services.EquipParam(item), own, Services.PlanesRank,
                putOn ? provider.Profession : 0, false, isCompare, putOn, isCompareMyself, showSlotGems);
            long score = Services.EquipScore(mPlayerEquipPropContext, provider, GetUpgradeLevel(), GetGems(),
                isMyself | isCompareMyself, out long blessScore);
            RefreshUI(score, blessScore);
            if (EquipLockUI) { EquipLockUI.gameObject.SetActive(own); EquipLockUI.Init(item.ItemIndex); }
            Services.InitShare(ShareItemBtn, item);
        }
        private void InitData(IEquipPropDataProvider provider, int itemId, EquipmentParam param,
            bool isMySelf, int rank, int wornProfession, bool preview = false, bool compare = false,
            bool putOn = false, bool compareMyself = false, bool showSlotGems = false)
        {
            mIsPutOn = putOn; mIsCompareMySelf = compareMyself; mShowSlotGems = showSlotGems;
            mEquipInfo = Services.EquipInfo(itemId);
            mIsCompare = compare;
            var suits = new List<int>();
            mEquipPropDataProvider = provider;
            if (rank == mEquipInfo.Rank) provider.GetSuitEquipClassIds(param.EquipSuitId, ref suits);
            // Preserve the original order: preview flags are assigned after
            // context construction and the initial upgrade-level query.
            mPlayerEquipPropContext = new PlayerEquipPropContext {
                EquipInfo = mEquipInfo, EquipParam = param, EquipedSuitIds = suits,
                UpgradeLevel = GetUpgradeLevel(), ServerRank = rank,
                EffectSpecialPropIdList = provider.GetEffectPropIds(mEquipInfo.Position, mItemData),
                EquipItemData = mItemData, PutEquipOnPlayerProfession = wornProfession };
            mIsMySelf = isMySelf; mIsPreview = preview;
            mIsSlotBlessing = GetUpgradeLevel() > Services.MaxEquipBaseLevel(provider.SubRank);
            mEquipBlessState = param.BlessLevel <= 0 ? BlessState.Normal
                : mEquipInfo.Rank == rank ? BlessState.BlessEffect : BlessState.BlessNotEffect;
        }
        private void RefreshUI(long score, long blessScore)
        {
            ItemDetailDialog.SetNameTextModifier(UpdateItemNameText).Init(ItemId, 0);
            RefreshSlotBlessingState();
            RefreshRequireLevelAndSubRank();
            RefreshShowStart(mEquipInfo);
            RefreshCombating(score, blessScore);
            ShowPromateStateSwitcher.SetState(false);
            RefreshEquipProp();
            RefreshAppendAppearance();
        }
        public void ShowEquipCabinetScore(int score)
        { ScoreStateSwitcher.SetState(ScoreType.EvaluteScore); EvaluateScoreText.Format(Services.Compact(score)); }
        public void ShowEquipCombatRating(long score)
        { ScoreStateSwitcher.SetState(ScoreType.CombatRating); ScoreText.Format(Services.Compact(score)); }
        public void RefreshShowStart(EquipmentDetailInfo info)
        { if (QualityStarIcon) QualityStarIcon.SetActive(info.ItemInfo.Quality >= ShowQualityStarQulity); }
        public void InitIEquipPromateBtnState()
        {
            if (!mIsMySelf || Services.EquipPurifyLimited || !Services.CanPurify(mItemData))
            { ShowPromateStateSwitcher.SetState(false); return; }
            bool state = false;
            if (mItemData != null)
            {
                state = Services.HasItem(mItemData.ItemIndex);
                EquipIsInPurifyStateSwitcher.SetState(Services.IsEquipInPurify(mItemData.ItemIndex));
            }
            ShowPromateStateSwitcher.SetState(state);
        }
        public void OnPromoteBtnClick()
        {
            if (Services.EquipPurifyLimited) return;
            Services.OpenPromote(this, mItemData, mEquipInfo.Position, mPlayerEquipPropContext.ServerRank,
                Services.Player.IsEquipWorn(mItemData.ItemIndex));
        }
        private void RefreshRequireLevelAndSubRank()
        {
            if (LevelText)
            {
                LevelText.gameObject.SetActive(true);
                Param.Level = Services.FinalEquipLevel(mEquipInfo, mEquipPropDataProvider.Level, Param.Level);
                LevelText.Format(Param.Level);
            }
            bool hideRange = mEquipInfo.Level < 0 || mEquipInfo.LevelExtension < 1;
            if (MiracleLevelRangeText)
            {
                MiracleLevelRangeText.gameObject.SetActive(!hideRange);
                if (!hideRange) MiracleLevelRangeText.Format(mEquipInfo.Level, mEquipInfo.Level + mEquipInfo.LevelExtension);
            }
            RefreshRankMatchState();
        }
        private void RefreshEquipProp()
        {
            IsPreviewStateSwitcher.SetState(mIsPreview);
            if (mIsPreview)
                EquipPropPanel.InitPreview(mEquipInfo,
                    Services.FinalEquipLevel(mEquipInfo, mEquipPropDataProvider.Level, Param.Level),
                    mPlayerEquipPropContext.UpgradeLevel, Param.BlessLevel, mPlayerEquipPropContext.ServerRank);
            else EquipPropPanel.Init(mPlayerEquipPropContext, -1, true, mIsCompare,
                mIsPutOn || mShowSlotGems ? GetGems() : new List<int>());
        }
        private void RefreshRankMatchState()
        {
            EquipBlessStateSwitcher.SetState(mEquipBlessState);
            EquipBlessViewStateSwitcher.Refresh(mEquipBlessState == BlessState.BlessEffect);
            if (mEquipBlessState == BlessState.Normal) return;
            int level = Param.Level, bless = Param.BlessLevel;
            BlessLevelText.Format(level + bless);
            bool effect = mEquipBlessState == BlessState.BlessEffect;
            var content = new List<string> {
                Services.Format(effect ? "ui_daily_dungeon_equip_level_with_bless_desc" : "ui_daily_dungeon_equip_level_not_bless_desc", level, bless),
                Services.Text("ui_daily_dungeon_equip_level_extra_prop_desc"),
                effect ? Services.EquipBlessPropEffectDescription(mEquipInfo.Rank)
                    : Services.Text("ui_daily_dungeon_equip_level_not_bless_red_desc") };
            Services.InitIntroduction(BlessLevelRuleBtn, "ui_daily_dungeon_dialog_equip_bless_title", content);
        }
        private void RefreshSlotBlessingState()
        {
            int maximum = Services.MaxEquipBaseLevel(mEquipPropDataProvider.SubRank);
            int upgrade = GetUpgradeLevel();
            SlotHasBlessStateSwitcher.SetState(mIsSlotBlessing);
            if (!mIsSlotBlessing) return;
            var content = new List<string> { Services.Format("ui_blessing_equip_level_tip_0", maximum, upgrade - maximum),
                Services.Text("ui_blessing_equip_level_tip_1"),
                Services.SeasonLevelUneffectDescription(mPlayerEquipPropContext.ServerRank),
                Services.Text("ui_blessing_equip_level_tip_3") };
            Services.InitIntroduction(SlotBlessLevelRuleBtn, "ui_blessing_level", content);
        }
        private int GetUpgradeLevel() => mIsPreview ? 0 : mEquipPropDataProvider.GetUpgradeLevel(mEquipInfo.Position);
        private List<int> GetGems()
        {
            if (mIsPutOn || mShowSlotGems || (mIsCompareMySelf && mItemData != null))
                return mEquipPropDataProvider.GetGems(mEquipInfo.Position) ?? new List<int>();
            return new List<int>();
        }
        private void UpdateItemNameText(WorldMultiLanguageText text)
        {
            if (!text) return;
            int upgrade = GetUpgradeLevel();
            string name = Services.ItemName(ItemDetailDialog.ItemInfo.ClassId);
            if (upgrade > 0) text.SetKey(mIsSlotBlessing ? "{0} <gradient=GreenRainbow>+{1}</gradient>" : "{0} +{1}", name, upgrade);
            else text.SetKey("{0}", name);
        }
        private void RefreshCombating(long score, long blessScore)
        {
            if (score == 0) { ScoreContent.SetActive(false); return; }
            ScoreContent.SetActive(true);
            if (ScorePropBtn)
            {
                ScorePropBtn.SetCanClick(!mPlayerEquipPropContext.HasRandomProp);
                ScorePropBtn.InitPowerDesc(mEquipInfo.Rank, mPlayerEquipPropContext.ServerRank, score - blessScore, blessScore);
            }
            ShowEquipCombatRating(score);
        }
        public void SetCombatRatingClick(bool canClick) => ScorePropBtn.SetCanClick(canClick);
        private bool ShouldShowAppendAppearanceIcon(int itemId) => itemId > 0 && !Services.AppendAppearanceLimited;
        private void RefreshAppendAppearance()
        {
            if (!AppearanceIconGo) return;
            int itemId = mEquipInfo.AppendAppearanceItemId;
            bool show = ShouldShowAppendAppearanceIcon(itemId);
            AppearanceIconGo.SetActive(show);
            if (show) AppearanceIconOwnedSwitcher.SetState(Services.Amount(itemId) > 0);
        }
        public void OnClickAppearanceIcon()
        {
            int itemId = mEquipInfo.AppendAppearanceItemId;
            if (!ShouldShowAppendAppearanceIcon(itemId)) return;
            bool owned = Services.Amount(itemId) > 0;
            string description = Services.Format(owned ? "ui_append_appearance_owned" : "ui_append_appearance_not_owned", Services.ItemName(itemId));
            var canvas = AppearanceIconGo.GetComponentInParent<Canvas>();
            Vector3 anchor = RectTransformUtility.WorldToScreenPoint(canvas ? canvas.worldCamera : null, AppearanceIconGo.transform.position);
            Services.PopupAppearanceTip(this, description, anchor, mAppearanceTipPivot, mAppearanceTipExtraOffset);
        }
        public void SetRestrictedMode() => EquipLockUI.gameObject.SetActive(false);
        private void SetCantOperateState()
        {
            if (EquipLockUI) EquipLockUI.gameObject.SetActive(false);
            if (ShareItemBtn) Services.InitShare(ShareItemBtn, null);
        }
        public void SetShareItemBtn(IEquipmentIconItem item) { if (ShareItemBtn) Services.InitShare(ShareItemBtn, item); }
        protected override void OnEnable()
        {
            base.OnEnable();
            Services.Player.OnEquipUpgrade += MainPlayer_OnEquipUpgrade;
            Services.Player.OnInlayGem += MainPlayer_OnGemChange;
            Services.Player.OnTakeOffGem += MainPlayer_OnGemChange;
            Services.Player.OnEquipUpdate += MainPlayer_OnEquipUpdate;
        }
        protected override void OnDisable()
        {
            base.OnDisable();
            if (Services.Player == null) return;
            Services.Player.OnEquipUpgrade -= MainPlayer_OnEquipUpgrade;
            Services.Player.OnInlayGem -= MainPlayer_OnGemChange;
            Services.Player.OnTakeOffGem -= MainPlayer_OnGemChange;
            Services.Player.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
        }
        private void MainPlayer_OnEquipUpgrade(int position, int level)
        { RefreshEquipProp(); UpdateItemNameText(ItemDetailDialog.NameText); }
        private void MainPlayer_OnGemChange(int position, int index, int itemId) => RefreshEquipProp();
        private void MainPlayer_OnEquipUpdate(int position, ulong from, ulong to)
        { if (mItemData != null && (mItemData.ItemIndex == from || mItemData.ItemIndex == to)) RefreshEquipProp(); }
    }
}
