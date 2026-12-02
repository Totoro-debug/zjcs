using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandMatchInfo
    {
        public int TargetCatalog;
        public object TargetNameArgument;
        public DateTime MatchStartTime, MatchTargetTime;
        public int AlreadyWaitSec;
    }
    public interface IMainlandMatchServices
    {
        bool PlayerAvailable { get; }
        bool IsInGameMatch { get; }
        bool IsLeader { get; }
        MainlandMatchInfo MatchInfo { get; }
        DateTime Now { get; }
        string Text(string key);
        event Action GameMatchUpdated, ConfirmStarted;
        void CancelMatch(Action completed);
    }
    public class GameMatchMiniPanel : MonoBehaviour
    {
        [SerializeField] private GameObject mContentGo;
        [SerializeField] private WorldMultiLanguageText mTitleText, mMatchTipText, mLeftTimeText;
        [SerializeField] private Button mCancelMatcBtn;
        [SerializeField] private List<int> mTargetCatalog;
        private WaitForSeconds mWaitForSeconds;
        private Coroutine mCoroutine;
        public IMainlandMatchServices Services { get; set; }
        protected virtual void Awake()
        {
            mWaitForSeconds = new WaitForSeconds(.1f);
            if (mCancelMatcBtn) mCancelMatcBtn.onClick.AddListener(OnCancelMatchClicked);
        }
        // Retain the original method name (the source spells this OnDestory).
        protected virtual void OnDestory()
        { if (mCancelMatcBtn) mCancelMatcBtn.onClick.RemoveListener(OnCancelMatchClicked); }
        protected void OnEnable()
        {
            Services.GameMatchUpdated += RefreshUI; Services.ConfirmStarted += HideContent; RefreshUI();
        }
        protected void OnDisable()
        {
            if (Services.PlayerAvailable) Services.GameMatchUpdated -= RefreshUI;
            Services.ConfirmStarted -= HideContent;
            if (mCoroutine != null) { StopCoroutine(mCoroutine); mCoroutine = null; }
        }
        private IEnumerator OnCounterTime()
        {
            while (true)
            {
                yield return mWaitForSeconds;
                if (!Services.PlayerAvailable) break;
                if (!Services.IsInGameMatch) continue;
                var info = Services.MatchInfo;
                double seconds = Math.Max((Services.Now - info.MatchStartTime).TotalSeconds + info.AlreadyWaitSec, 0);
                SetLeftTimeText(DateTime.MinValue.AddSeconds(seconds).ToString(Services.Text("DateTimeFormat_mmss")));
            }
            mCoroutine = null;
        }
        protected virtual void SetLeftTimeText(string text) => mLeftTimeText.SetKey(text);
        private void RefreshUI()
        {
            if (CheckTeamTargetCatalogVaild())
            {
                var info = Services.MatchInfo;
                if (mTitleText) mTitleText.Format(info.TargetNameArgument);
                if (mCancelMatcBtn) mCancelMatcBtn.gameObject.SetActive(Services.IsLeader);
                var duration = info.MatchTargetTime - info.MatchStartTime;
                mMatchTipText.Format(DateTime.MinValue.AddSeconds(duration.TotalSeconds + info.AlreadyWaitSec)
                    .ToString(Services.Text("DateTimeFormat_mmss")));
                if (!mContentGo.activeSelf) ShowContent();
                if (mCoroutine == null) mCoroutine = StartCoroutine(OnCounterTime());
            }
            else
            {
                if (mContentGo.activeSelf) HideContent();
                if (mCoroutine != null) { StopCoroutine(mCoroutine); mCoroutine = null; }
            }
        }
        private void OnCancelMatchClicked()
        { if (Services.IsInGameMatch && Services.IsLeader) Services.CancelMatch(HideContent); }
        protected virtual void HideContent() => mContentGo.SetActive(false);
        protected virtual void ShowContent() => mContentGo.SetActive(true);
        private bool CheckTeamTargetCatalogVaild()
            => Services.IsInGameMatch && (mTargetCatalog == null || mTargetCatalog.Contains(100) || mTargetCatalog.Contains(Services.MatchInfo.TargetCatalog));
    }
}
