using System;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandTeamChallengeStatus { public int SeasonStatus; }
    public sealed class MainlandTeamChallengePass
    {
        public bool EnteredPrepareDaily, SettlementRewardReady;
        public long BetTeamId;
    }
    public interface IMainlandTeamChallengeTipServices
    {
        bool PlayerAvailable { get; }
        bool IsFunctionLimited(int type);
        MainlandTeamChallengePass CurrentPassData { get; }
        void HookStatus(Action<MainlandTeamChallengeStatus> handler);
        void UnhookStatus(Action<MainlandTeamChallengeStatus> handler);
        void HookPass(Action<MainlandTeamChallengePass> handler);
        void UnhookPass(Action<MainlandTeamChallengePass> handler);
    }
    [Serializable] public sealed class TipDotTeamChallengeHasTipConditionNode : TipDotConditionNodeBase
    {
        private MainlandTeamChallengeStatus mStatus;
        private MainlandTeamChallengePass mPlayerPassData;
        public IMainlandTeamChallengeTipServices Services { get; set; }
        public override void Init()
        {
            base.Init();
            if (!Services.PlayerAvailable) return;
            Services.HookPass(OnPassData); Services.HookStatus(OnStatus);
        }
        public override void Release()
        {
            if (Services.PlayerAvailable) { Services.UnhookPass(OnPassData); Services.UnhookStatus(OnStatus); }
            base.Release();
        }
        private void OnStatus(MainlandTeamChallengeStatus status) { mStatus = status; SetDirty(); }
        private void OnPassData(MainlandTeamChallengePass data) { mPlayerPassData = data; SetDirty(); }
        public override bool CheckShowTip()
        {
            if (!Services.PlayerAvailable || Services.IsFunctionLimited(40) || mStatus == null) return false;
            switch (mStatus.SeasonStatus)
            {
                case 0: return mPlayerPassData == null;
                case 2: return mPlayerPassData != null && !Services.CurrentPassData.EnteredPrepareDaily;
                case 6: case 8: case 10: case 12: return mPlayerPassData != null && mPlayerPassData.BetTeamId <= 0;
                case 15: return mPlayerPassData != null && mPlayerPassData.SettlementRewardReady;
                default: return false;
            }
        }
        public override TipDotNodeBase Clone() => new TipDotTeamChallengeHasTipConditionNode();
    }
}
