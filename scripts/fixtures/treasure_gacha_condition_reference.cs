using System;using System.Linq;using Zjcs.Offline.Progression;
public sealed class TreasureGachaConditionReference {
readonly Func<int,TreasureCondition> read;
public TreasureGachaConditionReference(Func<int,TreasureCondition> read){this.read=read;}
TreasureCondition Condition(int id)=>read(id);
        public bool IsSeriesOpen(TreasureGachaSeries series, OfflinePlayerProgress player, DateTime localNow,
            long createdAtUnixSeconds, out DateTime? nextOpenTime)
        {
            nextOpenTime = null;
            if (series == null || player == null) return false;
            if (!HasMap(player, series.MapClassId)) return false;
            if (series.ConditionType == "MapUnlockCondition")
                return HasMap(player, series.ConditionMapClassId);
            if (series.ConditionType != "CompositeAndCondition") return false;

            DateTime? latestRankOpenTime = null;
            bool rankConditionsMet = true;
            foreach (int id in series.ConditionIds ?? Array.Empty<int>())
            {
                TreasureCondition condition = Condition(id);
                if (condition == null) return false;
                if (condition.Type == "MapUnlockCondition")
                {
                    if (!HasMap(player, condition.MapClassId)) return false;
                    continue;
                }
                if (condition.Type != "ServerRankUnlockDaysCondition" || player.Rank < condition.Rank
                    || condition.IsOnlyRank && player.Rank != condition.Rank)
                    return false;
                long unlockUnix = RankUnlockUnixSeconds(player, condition.Rank, createdAtUnixSeconds);
                if (unlockUnix <= 0) return false;
                DateTime rankTime = DateTimeOffset.FromUnixTimeSeconds(unlockUnix).ToLocalTime().DateTime;
                int rankDays = RankDayCount(rankTime, localNow);
                if (!CompareRankDays(rankDays, condition.Op, condition.Days))
                {
                    rankConditionsMet = false;
                    if (condition.Op == ">=" || condition.Op == ">")
                    {
                        DateTime opensAt = rankTime.Date.AddDays(condition.Days
                            + (condition.Op == ">" ? 1 : 0));
                        if (!latestRankOpenTime.HasValue || opensAt > latestRankOpenTime.Value)
                            latestRankOpenTime = opensAt;
                    }
                }
            }
            if (!rankConditionsMet)
            {
                nextOpenTime = latestRankOpenTime;
                return false;
            }
            return true;
        }

        public bool IsSeriesPreview(TreasureGachaSeries series, OfflinePlayerProgress player, DateTime localNow,
            long createdAtUnixSeconds, out DateTime opensAt)
        {
            opensAt = default;
            if (series == null || series.PreviewDuration <= 0 || player == null || !HasMap(player, series.MapClassId)
                || series.ConditionType != "CompositeAndCondition") return false;
            DateTime? candidate = null;
            foreach (int id in series.ConditionIds ?? Array.Empty<int>())
            {
                TreasureCondition condition = Condition(id);
                if (condition == null) return false;
                if (condition.Type == "MapUnlockCondition")
                {
                    if (!HasMap(player, condition.MapClassId)) return false;
                    continue;
                }
                if (condition.Type != "ServerRankUnlockDaysCondition" || player.Rank < condition.Rank
                    || condition.IsOnlyRank && player.Rank != condition.Rank) return false;
                long unlockUnix = RankUnlockUnixSeconds(player, condition.Rank, createdAtUnixSeconds);
                if (unlockUnix <= 0) return false;
                DateTime rankTime = DateTimeOffset.FromUnixTimeSeconds(unlockUnix).ToLocalTime().DateTime;
                int rankDays = RankDayCount(rankTime, localNow);
                if (CompareRankDays(rankDays, condition.Op, condition.Days)) return false;
                DateTime time = rankTime.Date.AddDays(condition.Days
                    + (condition.Op == ">" ? 1 : 0));
                if (!candidate.HasValue || time > candidate.Value) candidate = time;
            }
            if (!candidate.HasValue || localNow >= candidate.Value || localNow < candidate.Value.AddHours(-series.PreviewDuration))
                return false;
            opensAt = candidate.Value;
            return true;
        }

        public int RankDays(OfflinePlayerProgress player, int rank, DateTime localNow, long createdAtUnixSeconds)
        {
            if (player == null || player.Rank < rank || rank <= 0) return -1;
            long unlock = RankUnlockUnixSeconds(player, rank, createdAtUnixSeconds);
            if (unlock <= 0) return -1;
            DateTime start = DateTimeOffset.FromUnixTimeSeconds(unlock).ToLocalTime().DateTime;
            return Math.Max(0, RankDayCount(start, localNow));
        }

        private static int RankDayCount(DateTime rankUnlockTime, DateTime localNow)
        {
            return (localNow.Date - rankUnlockTime.Date).Days;
        }

        private static bool CompareRankDays(int value, string op, int target)
        {
            switch (op)
            {
                case ">": return value > target;
                case "<": return value < target;
                case "=": return value == target;
                case "<=": return value <= target;
                case "!=": return value != target;
                case ">=":
                default: return value >= target;
            }
        }

        private static bool HasMap(OfflinePlayerProgress player, int mapClassId)
        {
            return mapClassId > 0 && player.UnlockedMapClassIds != null && player.UnlockedMapClassIds.Contains(mapClassId);
        }

        private static long RankUnlockUnixSeconds(OfflinePlayerProgress player, int rank, long createdAtUnixSeconds)
        {
            OfflineRankUnlockTime value = player.RankUnlockTimes?.FirstOrDefault(item => item.Rank == rank);
            if (value != null) return value.UnixSeconds;
            return player.Rank >= rank ? createdAtUnixSeconds : 0;
        }

}
