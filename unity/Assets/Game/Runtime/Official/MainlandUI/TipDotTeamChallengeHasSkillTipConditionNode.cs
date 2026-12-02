using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandChallengePlayer
    {
        public bool JoinedSuccessfully;
        public object SkillPlanRef, EquipPlanRef, TreasurePlanRef;
    }
    public interface IMainlandChallengeSkillTipServices
    {
        bool PlayerAvailable { get; }
        bool IsFunctionLimited(int type);
        int SeasonStatus { get; }
        // Original status, profession, plan clear, skill update, equipment
        // message and the three server plan-function update subscriptions.
        IDisposable SubscribeRefresh(Action refresh);
        UniTask<MainlandChallengePlayer> QueryLatestPlayer(CancellationToken token);
        bool PlanFunctionEnabled(int planType);
        bool TryGetPlanIndex(object reference, out int index);
        bool IsPlanContentUsable(int planType, int index);
        bool ShowSkillRedDot(int plan, int itemType);
    }
    [Serializable] public sealed class TipDotTeamChallengeHasSkillTipConditionNode : TipDotConditionNodeBase
    {
        private IDisposable mDisposable;
        private bool mShowTip;
        private CancellationTokenSource cancellation;
        public IMainlandChallengeSkillTipServices Services { get; set; }
        public override void Init()
        { base.Init(); mDisposable = Services.SubscribeRefresh(TryRefresh); TryRefresh(); }
        public override void Release()
        { ClearCancellation(); mDisposable?.Dispose(); mDisposable = null; base.Release(); }
        private void TryRefresh()
        {
            if (!Services.PlayerAvailable) return;
            if (Services.IsFunctionLimited(40) || Services.SeasonStatus != 2)
            {
                ClearCancellation();
                if (mShowTip) { mShowTip = false; SetDirty(); }
            }
            else
            { ClearCancellation(); cancellation = new CancellationTokenSource(); RefreshTip(cancellation.Token).Forget(); }
        }
        private async UniTaskVoid RefreshTip(CancellationToken token)
        {
            var player = await Services.QueryLatestPlayer(token);
            bool previous = mShowTip;
            if (player == null || !player.JoinedSuccessfully) mShowTip = false;
            else
            {
                bool skill = Services.PlanFunctionEnabled(1), equip = Services.PlanFunctionEnabled(2), treasure = Services.PlanFunctionEnabled(3);
                bool hasSkill = Services.TryGetPlanIndex(player.SkillPlanRef, out int skillIndex);
                bool hasEquip = Services.TryGetPlanIndex(player.EquipPlanRef, out int equipIndex);
                bool hasTreasure = Services.TryGetPlanIndex(player.TreasurePlanRef, out int treasureIndex);
                if (skill && !hasSkill || equip && !hasEquip || treasure && !hasTreasure) mShowTip = true;
                else if (skill && !Services.IsPlanContentUsable(1, skillIndex)
                    || equip && !Services.IsPlanContentUsable(2, equipIndex)
                    || treasure && !Services.IsPlanContentUsable(3, treasureIndex)) mShowTip = true;
                else mShowTip = skill && (Services.ShowSkillRedDot(skillIndex, 100) || Services.ShowSkillRedDot(skillIndex, 101));
            }
            if (previous != mShowTip) SetDirty(); ClearCancellation();
        }
        private void ClearCancellation()
        { var old = cancellation; cancellation = null; old?.Cancel(); old?.Dispose(); }
        public override bool CheckShowTip() => Services.PlayerAvailable && !Services.IsFunctionLimited(40) && Services.SeasonStatus == 2 && mShowTip;
        public override TipDotNodeBase Clone() => new TipDotTeamChallengeHasSkillTipConditionNode();
    }
}
