using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.MainlandUI
{
    // Original MapSelectPanelItem: native fields/state, refresh order, unlock
    // acknowledgement, progress formatting, condition observation and clicks.
    public sealed class MapSelectPanelItem : MonoBehaviour
    {
        private enum State { Lock, Unlock }
        [Serializable] private sealed class ConditionDisplay
        {
            [SerializeField] private WorldStateSwitcher<bool> mConditionStateSwitcher;
            [field: SerializeField] public int ConditionId { get; private set; }
            public void Refresh(IMainlandMapServices services)
            { if (services.HasCondition(ConditionId)) mConditionStateSwitcher.SetState(services.ConditionMet(ConditionId)); }
        }

        [SerializeField] private Color mZeroFillColor;
        [SerializeField] private WorldMultiLanguageText mNameText, mProgressText, mTopSurPassNumberText;
        [SerializeField] private Button mButton;
        [SerializeField] private Slider mProgressSlider;
        [SerializeField] private GameObject mTopSurPassNumberObj;
        [SerializeField] private Component mTipDotLinker;
        [SerializeField] private WorldStateSwitcher<State> mLockSwitcher;
        [SerializeField] private List<ConditionDisplay> mConditionDisplays;
        [field: SerializeField] public int MapClassId { get; private set; }
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private readonly List<IMapSelectFirstUnlockController> mFirstUnlockControllers = new List<IMapSelectFirstUnlockController>();
        private CancellationTokenSource refreshCancellation;
        private bool mIsFirstUnlocked;
        public IMainlandMapServices Services { get; set; }

        private void Awake() => mFirstUnlockControllers.AddRange(GetComponents<IMapSelectFirstUnlockController>());
        private void OnEnable()
        {
            mButton.onClick.AddListener(OnBtnClick);
            foreach (var condition in mConditionDisplays)
                if (Services.HasCondition(condition.ConditionId))
                    subscriptions.Add(Services.ObserveCondition(condition.ConditionId, RefreshConditionDisplays));
            Services.RegisterMapItem(this);
            Services.WorldMapActivated += OnWorldMapActivated;
            Refresh();
        }
        private void OnDisable()
        {
            ClearRefreshCancellation();
            Services.UnregisterMapItem(this);
            mButton.onClick.RemoveListener(OnBtnClick);
            foreach (var subscription in subscriptions) subscription.Dispose();
            subscriptions.Clear();
            if (Services.PlayerAvailable) Services.WorldMapActivated -= OnWorldMapActivated;
        }
        private void OnDestroy()
        { foreach (var subscription in subscriptions) subscription.Dispose(); subscriptions.Clear(); }
        private void OnWorldMapActivated(int mapClassId) { if (mapClassId == MapClassId) Refresh(); }
        public void Refresh()
        {
            if (Services.IsHookFirstUnlock) return;
            ClearRefreshCancellation();
            refreshCancellation = new CancellationTokenSource();
            RefreshInfo(refreshCancellation.Token).Forget();
        }
        private async UniTaskVoid RefreshInfo(CancellationToken token)
        {
            mIsFirstUnlocked = false;
            mNameText.SetKey(Services.MapNameKey(MapClassId));
            var state = Services.IsMapAccessible(MapClassId) ? State.Unlock : State.Lock;
            mLockSwitcher.SetState(state);
            if (state == State.Unlock)
            {
                Services.BindMapTipDot(mTipDotLinker, MapClassId);
                if (!Services.ClientUnlockShown(MapClassId)
                    && await Services.RequestClientUnlockShown(MapClassId, token))
                {
                    Services.AcknowledgeClientUnlockShown(MapClassId);
                    mIsFirstUnlocked = true;
                }
            }
            foreach (var controller in mFirstUnlockControllers) controller.Refresh(MapClassId, mIsFirstUnlocked);
            int percent = Services.WorldMapProgress(MapClassId) / 100;
            RefreshProgressText(percent);
            mProgressSlider.value = percent;
            mTopSurPassNumberObj.SetActive(false);
            if (MapClassId == Services.LastActiveWorldMapClassId)
            {
                var reply = await Services.QueryMapRankingSurpass(token);
                mTopSurPassNumberObj.SetActive(!reply.Error);
                mTopSurPassNumberText.Format(reply.SignificantPercentArgument);
            }
            RefreshConditionDisplays();
            ClearRefreshCancellation();
        }
        private void RefreshConditionDisplays()
        { foreach (var condition in mConditionDisplays) condition.Refresh(Services); }
        private void OnBtnClick()
        {
            if (mLockSwitcher.State == State.Lock) { Services.SystemMessage("ui_no_lock_text"); return; }
            Services.PublishMapSelected(Services.OverrideEnterMapClassId(MapClassId));
        }
        private void RefreshProgressText(int progress)
        {
            if (progress >= 10) mProgressText.SetKey("{0}", progress);
            else if (progress == 0) mProgressText.SetKey("<color=#{0}>0</color>", ColorUtility.ToHtmlStringRGB(mZeroFillColor));
            else mProgressText.SetKey("<color=#{0}>0</color>{1}", ColorUtility.ToHtmlStringRGB(mZeroFillColor), progress);
        }
        private void ClearRefreshCancellation()
        { refreshCancellation?.Cancel(); refreshCancellation?.Dispose(); refreshCancellation = null; }
    }
}
