using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Official.ProfessionUI
{
    public interface IDailyDungeonDifficultyTipServices : IDailyDungeonTipServices
    {
        IReadOnlyCollection<int> GetUnlockedDifficulties(int dungeonBattleId);
        bool CanUnlockDifficulty(int dungeonBattleId, int difficulty);
        event Action<long, long> CombatRatingChanged;
        event Action<int, int, int> BestGradeUpdated;
        event Action<int, int> UnlockedDifficultyUpdated;
    }

    [Serializable]
    public sealed class TipDotDailyDungeonCanUnlockDifficultyConditionNode : TipDotConditionNodeBase
    {
        public List<int> DifficultyList;
        private bool mHasInfo;
        private int mDungeonBattleId = -1;
        public IDailyDungeonDifficultyTipServices DungeonServices { get; set; }

        public override void Init()
        {
            base.Init();
            var info = GetInstanceInfo<IDailyDungeonTipDotInstanceInfo>();
            if (info != null)
            {
                mDungeonBattleId = info.DungeonBattleId;
                if (info.DailyDungeonDifficulty.HasValue) DifficultyList = new List<int> { info.DailyDungeonDifficulty.Value };
            }
            if (mDungeonBattleId >= 0) mHasInfo = DungeonServices.HasDungeon(mDungeonBattleId);
            DungeonServices.CombatRatingChanged += OnCombatRatingChanged;
            DungeonServices.BestGradeUpdated += OnBestGradeUpdated;
            DungeonServices.UnlockedDifficultyUpdated += OnUnlockedDifficultyUpdated;
            DungeonServices.MapStatusUpdated += SetDirty;
        }

        public override void Release()
        {
            if (DungeonServices != null)
            {
                DungeonServices.CombatRatingChanged -= OnCombatRatingChanged;
                DungeonServices.BestGradeUpdated -= OnBestGradeUpdated;
                DungeonServices.UnlockedDifficultyUpdated -= OnUnlockedDifficultyUpdated;
                DungeonServices.MapStatusUpdated -= SetDirty;
            }
            mHasInfo = false;
            base.Release();
        }

        private void OnCombatRatingChanged(long previous, long current) { if (previous <= current) SetDirty(); }
        private void OnBestGradeUpdated(int dungeon, int difficulty, int grade) => SetDirty();
        private void OnUnlockedDifficultyUpdated(int dungeon, int difficulty) { if (mHasInfo && dungeon == mDungeonBattleId) SetDirty(); }

        public override bool CheckShowTip()
        {
            if (!mHasInfo || DifficultyList == null || DifficultyList.Count == 0) return false;
            var unlocked = DungeonServices.GetUnlockedDifficulties(mDungeonBattleId);
            foreach (int difficulty in DifficultyList)
                if ((unlocked == null || !unlocked.Contains(difficulty)) && DungeonServices.CanUnlockDifficulty(mDungeonBattleId, difficulty)) return true;
            return false;
        }

        public override TipDotNodeBase Clone()
        {
            var clone = new TipDotDailyDungeonCanUnlockDifficultyConditionNode();clone.Fill(this);return clone;
        }

        public void Fill(TipDotNodeBase source)
        {
            if (!(source is TipDotDailyDungeonCanUnlockDifficultyConditionNode value)) throw new ArgumentException(GetType().Name, nameof(source));
            Fill(value);
        }

        public void Fill(TipDotDailyDungeonCanUnlockDifficultyConditionNode source)
            => DifficultyList = source.DifficultyList == null ? null : new List<int>(source.DifficultyList);
    }
}
