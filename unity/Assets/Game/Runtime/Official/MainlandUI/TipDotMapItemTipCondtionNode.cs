using System;
using System.Collections.Generic;
using Zjcs.Official.HomeTipDots;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandMapProgressAchievement
    {
        public int Id, MapClassId, MapProgress;
    }
    public interface IMainlandMapTipServices
    {
        bool PlayerAvailable { get; }
        IReadOnlyList<MainlandMapProgressAchievement> MapProgressAchievements { get; }
        event Action MapProgressAchievementUpdated;
        int WorldMapProgress(int mapClassId);
        bool CanGetAchievementReward(int achievementId);
    }
    [Serializable] public sealed class TipDotMapItemTipCondtionNode : TipDotConditionNodeBase
    {
        public List<int> MapClassIdList;
        private IReadOnlyList<MainlandMapProgressAchievement> mAchievementInfos;
        public IMainlandMapTipServices Services { get; set; }
        public override void Init()
        {
            base.Init();
            var instance = GetInstanceInfo<MapNodeInstanceInfo>();
            if (instance != null) MapClassIdList = new List<int> { instance.MapId };
            mAchievementInfos = Services.MapProgressAchievements;
            Services.MapProgressAchievementUpdated += OnUpdated;
        }
        public override void Release()
        { if (Services.PlayerAvailable) Services.MapProgressAchievementUpdated -= OnUpdated; base.Release(); }
        private void OnUpdated() => SetDirty();
        public override bool CheckShowTip()
        {
            if (mAchievementInfos == null) return false;
            foreach (int map in MapClassIdList) if (GetState(map)) return true;
            return false;
        }
        private bool GetState(int map)
        {
            int progress = Services.WorldMapProgress(map);
            for (int index = mAchievementInfos.Count - 1; index >= 0; index--)
            {
                var info = mAchievementInfos[index];
                if (info.MapClassId == map)
                {
                    bool claimable = Services.CanGetAchievementReward(info.Id);
                    if (progress >= info.MapProgress && claimable) return true;
                }
            }
            return false;
        }
        public override TipDotNodeBase Clone() => new TipDotMapItemTipCondtionNode {
            MapClassIdList = MapClassIdList == null ? null : new List<int>(MapClassIdList)
        };
    }
}
