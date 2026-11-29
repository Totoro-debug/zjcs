using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    public interface IDailyDungeonFreeCountTipServices : IDailyDungeonTipServices
    {
        bool HasPlayer { get; }
        bool IsDailyDungeonUnlocked();
        int GetEntryMapClassId(int dungeonBattleId);
        IReadOnlyCollection<int> GetUnlockedDifficulties(int dungeonBattleId);
        IEnumerable<int> UnlockedDungeonIds { get; }
        int CompareMapsAndReturnOrder(int currentMap, int currentOrder, int targetMap, out int targetOrder);
        int RemainingCount { get; }
        bool IsInGameMatch { get; }
        bool TryGetDailyDungeonMatch(out int dungeonBattleId, out int difficulty);
        bool IsMaximumDifficulty(int dungeonBattleId, int difficulty);
        IDisposable SubscribeEnterNewDay(Action callback);
        event Action<int> RemainingCountUpdated;
        event Action<int, int> UnlockedDifficultyUpdated;
        event Action GameMatchUpdated;
    }

    [Serializable]
    public sealed class TipDotDailyDungeonFreeCountCondtionNode : TipDotConditionNodeBase
    {
        public int DungeonBattleId = -1;
        public int MapClassId = -1;
        public bool IsOnlyLastDailyDungeon = true;
        public List<int> DifficultyList;
        private IDisposable daySubscription;
        public IDailyDungeonFreeCountTipServices DungeonServices { get; set; }

        public override void Init()
        {
            base.Init();
            var info = GetInstanceInfo<IDailyDungeonTipDotInstanceInfo>();
            if (info != null)
            {
                if (!DungeonServices.HasDungeon(info.DungeonBattleId))
                {
                    Debug.LogError("TipDotDailyDungeonFreeCountCondtionNode: missing dungeon configuration " + info.DungeonBattleId);
                    return;
                }
                if (!info.DailyDungeonDifficulty.HasValue)
                {
                    Debug.LogError("TipDotDailyDungeonFreeCountCondtionNode: difficulty instance parameter is required.");
                    return;
                }
                DungeonBattleId = info.DungeonBattleId;
                MapClassId = DungeonServices.GetEntryMapClassId(DungeonBattleId);
                IsOnlyLastDailyDungeon = info.IsOnlyShowLastDailyDungeon;
                DifficultyList.Clear();
                DifficultyList.Add(info.DailyDungeonDifficulty.Value);
            }
            daySubscription = DungeonServices.SubscribeEnterNewDay(SetDirty);
            if (DungeonServices.HasPlayer)
            {
                DungeonServices.RemainingCountUpdated += OnRemainingCountUpdated;
                DungeonServices.MapStatusUpdated += SetDirty;
                DungeonServices.UnlockedDifficultyUpdated += OnUnlockedDifficultyUpdated;
                DungeonServices.GameMatchUpdated += SetDirty;
            }
        }

        public override void Release()
        {
            if (DungeonServices.HasPlayer)
            {
                DungeonServices.RemainingCountUpdated -= OnRemainingCountUpdated;
                DungeonServices.MapStatusUpdated -= SetDirty;
                DungeonServices.UnlockedDifficultyUpdated -= OnUnlockedDifficultyUpdated;
                DungeonServices.GameMatchUpdated -= SetDirty;
            }
            daySubscription?.Dispose();
            base.Release();
        }

        public override bool CheckShowTip()
        {
            if (!DungeonServices.HasPlayer) return false;
            if (!DungeonServices.IsDailyDungeonUnlocked()) return false;
            if (DungeonBattleId >= 0)
            {
                var unlocked = DungeonServices.GetUnlockedDifficulties(DungeonBattleId);
                if (unlocked == null) return false;
                int highestDungeon = DungeonServices.UnlockedDungeonIds.Max();
                if (DungeonBattleId != highestDungeon && IsOnlyLastDailyDungeon) return false;
                if (DifficultyList.Count != 0)
                {
                    int highestDifficulty = 0;
                    foreach (int difficulty in unlocked) if (difficulty > highestDifficulty) highestDifficulty = difficulty;
                    if (!DifficultyList.Contains(highestDifficulty)) return false;
                }
            }
            if (MapClassId > 0 && IsOnlyLastDailyDungeon)
            {
                int currentMap = -1, currentOrder = 0;
                foreach (int dungeon in DungeonServices.UnlockedDungeonIds)
                {
                    int targetMap = DungeonServices.GetEntryMapClassId(dungeon);
                    if (DungeonServices.CompareMapsAndReturnOrder(currentMap, currentOrder, targetMap, out int targetOrder) < 0)
                    {
                        currentMap = targetMap;
                        currentOrder = targetOrder;
                    }
                }
                if (MapClassId != currentMap) return false;
            }
            int count = DungeonServices.RemainingCount;
            if (count <= 0) return false;
            if (DungeonServices.IsInGameMatch && DungeonServices.TryGetDailyDungeonMatch(out int matchedDungeon, out int matchedDifficulty)
                && DungeonServices.IsMaximumDifficulty(matchedDungeon, matchedDifficulty)) return false;
            TipDotInfo.Data = count.ToString();
            return true;
        }

        private void OnRemainingCountUpdated(int count) => SetDirty();
        private void OnUnlockedDifficultyUpdated(int dungeon, int difficulty) => SetDirty();

        public override TipDotNodeBase Clone()
        {
            var clone = new TipDotDailyDungeonFreeCountCondtionNode();clone.Fill(this);return clone;
        }

        public void Fill(TipDotNodeBase source)
        {
            if (!(source is TipDotDailyDungeonFreeCountCondtionNode value)) throw new ArgumentException(GetType().Name, nameof(source));
            Fill(value);
        }

        public void Fill(TipDotDailyDungeonFreeCountCondtionNode source)
        {
            DungeonBattleId = source.DungeonBattleId;
            MapClassId = source.MapClassId;
            IsOnlyLastDailyDungeon = source.IsOnlyLastDailyDungeon;
            DifficultyList = source.DifficultyList == null ? null : new List<int>(source.DifficultyList);
        }
    }
}
