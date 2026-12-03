using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.World.NativeLabelUI
{
    public abstract class WorldRegionDescriptionView : MonoBehaviour
    {
        [Header("区域名字")]
        [SerializeField] protected List<MultiLanguageText> mRegionNameTexts;
        [Header("区域探索度")]
        [SerializeField] protected List<MultiLanguageText> mProgressTexts;
        [Header("区域等级")]
        [SerializeField] public MultiLanguageText mRegionLevelText;
        [Header("区域推荐战力")]
        [SerializeField] private MultiLanguageText mRegionCombatRatingText;
        [Header("区域名以外显示内容的节点")]
        [SerializeField] protected GameObject mExtendSlot;
        [Header("区域强调类物件的挂载父节点，不缩放")]
        [SerializeField] private Transform mHighlightSlotWithoutScale;

        protected int mMapClassId;
        protected int mRegion = -1;
        private bool isMember;
        private Action unsubscribePlayer;
        private Action unsubscribeProgress;

        public void Init(int mapClassId, int region)
        {
            mMapClassId = mapClassId;
            mRegion = region;
            ConfigureRegion();
            isMember = IsTeamMember;
            RegionDescriptionText.SetHeader(mRegionNameTexts, RegionNameKey, mRegionLevelText,
                RegionLevel, mRegionCombatRatingText, CompactCombatRating);
            RefreshProgressText();
            RefreshDetails();
        }

        protected void OnEnable()
        {
            SubscribePlayer();
            RefreshProgressText();
        }

        protected void OnDisable()
        {
            unsubscribePlayer?.Invoke();
            unsubscribePlayer = null;
            unsubscribeProgress = null;
        }

        protected void BindPlayer<TStatus>(Action<Action<int, List<int>>> beginProgress,
            Action<Action<int, List<int>>> endProgress,
            Action<Action<int, int, TStatus, TStatus>> beginStatus,
            Action<Action<int, int, TStatus, TStatus>> endStatus)
        {
            void OnProgress(int mapId, List<int> _) { if (mapId == mMapClassId) RefreshProgressText(); }
            void OnStatus(int mapId, int region, TStatus before, TStatus after)
            {
                if (mapId == mMapClassId && ConfiguredRegion == region) RefreshDetails();
            }

            beginProgress(OnProgress);
            beginStatus(OnStatus);
            unsubscribeProgress = () => endProgress(OnProgress);
            unsubscribePlayer = () =>
            {
                endStatus(OnStatus);
                StopProgressUpdates();
            };
        }

        private void StopProgressUpdates()
        {
            unsubscribeProgress?.Invoke();
            unsubscribeProgress = null;
        }

        private void RefreshProgressText() => RegionDescriptionText.RefreshProgress(mProgressTexts,
            ReadProgress, IsPublicRegion, StopProgressUpdates);

        private void RefreshDetails() => RegionDescriptionText.RefreshDetails(mExtendSlot, isMember, IsPrivateRegion);

        protected abstract void ConfigureRegion();
        protected abstract void SubscribePlayer();
        protected abstract bool IsTeamMember { get; }
        protected abstract int? ConfiguredRegion { get; }
        protected abstract string RegionNameKey { get; }
        protected abstract int RegionLevel { get; }
        protected abstract object CompactCombatRating();
        protected abstract int ReadProgress();
        protected abstract bool IsPublicRegion();
        protected abstract bool IsPrivateRegion();
    }
}
