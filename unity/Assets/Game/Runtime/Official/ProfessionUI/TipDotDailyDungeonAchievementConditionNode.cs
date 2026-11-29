using System;

namespace Zjcs.Official.ProfessionUI
{
    public interface IDailyDungeonTipDotInstanceInfo : INodeInstanceInfo
    {
        int DungeonBattleId { get; }
        int? DailyDungeonDifficulty { get; }
        bool IsOnlyShowLastDailyDungeon { get; }
    }

    // Projections of the original dungeon parser, visibility and achievement
    // queries. The existing profession player/rules retain base subscriptions.
    public interface IDailyDungeonTipServices
    {
        bool HasDungeon(int dungeonBattleId);
        event Action MapStatusUpdated;
    }

    public interface IDailyDungeonAchievementTipServices : IDailyDungeonTipServices
    {
        bool IsDungeonUnlocked(int dungeonBattleId);
        bool IsDifficultyVisible(int dungeonBattleId, int difficulty);
        bool CanClaimPersonalGrade(int dungeonBattleId, int difficulty);
        bool CanClaimDomainTopGrade(int dungeonBattleId, int difficulty);
    }

    [Serializable]
    public sealed class TipDotDailyDungeonAchievementConditionNode : TipDotAchievementConditionNode
    {
        public bool CheckPersonalGrade;
        public bool CheckTopGrade;
        private int mDungeonBattleId = -1;
        private int? mDifficulty;
        private bool mHasInfo;
        public IDailyDungeonAchievementTipServices DungeonServices { get; set; }

        public override void Init()
        {
            base.Init();
            var info = GetInstanceInfo<IDailyDungeonTipDotInstanceInfo>();
            if (info != null)
            {
                mDungeonBattleId = info.DungeonBattleId;
                mDifficulty = info.DailyDungeonDifficulty;
            }
            if (mDungeonBattleId > 0) mHasInfo = DungeonServices.HasDungeon(mDungeonBattleId);
            DungeonServices.MapStatusUpdated += SetDirty;
        }

        public override void Release()
        {
            if (DungeonServices != null) DungeonServices.MapStatusUpdated -= SetDirty;
            base.Release();
        }

        public override bool CheckShowTip()
        {
            if (!mHasInfo || !mDifficulty.HasValue) return false;
            // Preserve the current client's negated parser IsLimit gate, even
            // though the base achievement node uses a different branch.
            if (!Player.IsFunctionLimit(136)) return false;
            if (!DungeonServices.IsDungeonUnlocked(mDungeonBattleId)) return false;
            if (!DungeonServices.IsDifficultyVisible(mDungeonBattleId, mDifficulty.Value)) return false;
            if (CheckPersonalGrade && DungeonServices.CanClaimPersonalGrade(mDungeonBattleId, mDifficulty.Value)) return true;
            if (CheckTopGrade && DungeonServices.CanClaimDomainTopGrade(mDungeonBattleId, mDifficulty.Value)) return true;
            return false;
        }

        public override TipDotNodeBase Clone()
        {
            var clone = new TipDotDailyDungeonAchievementConditionNode();
            clone.Fill(this);
            return clone;
        }

        public override void Fill(TipDotNodeBase source)
        {
            if (!(source is TipDotDailyDungeonAchievementConditionNode value)) throw new ArgumentException(GetType().Name, nameof(source));
            Fill(value);
        }

        public void Fill(TipDotDailyDungeonAchievementConditionNode source)
        {
            CheckPersonalGrade = source.CheckPersonalGrade;
            CheckTopGrade = source.CheckTopGrade;
            AchievementTypeAndParamList = source.AchievementTypeAndParamList == null ? null
                : source.AchievementTypeAndParamList.ConvertAll(value => value == null ? null : value.Clone());
        }
    }
}
