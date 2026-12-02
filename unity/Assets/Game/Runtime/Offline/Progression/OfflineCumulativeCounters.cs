using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.TreasureTaskRules;

namespace Zjcs.Offline.Progression
{
    [Serializable]
    public sealed class OfflineCumulativeCounter
    {
        public int DataType;
        public string ParamsKey;
        public long Value;
    }

    // The official player reads by data category and ParamsKey, without using key.Equals().
    public static class OfflineCumulativeCounters
    {
        public static bool IsValid(List<OfflineCumulativeCounter> records)
        {
            if (records == null || records.Count > 20000) return false;
            var identities = new HashSet<(int, string)>();
            return records.All(row => row != null && row.DataType > 0
                && Enum.IsDefined(typeof(BlackboardDataType), row.DataType)
                && !string.IsNullOrEmpty(row.ParamsKey) && row.ParamsKey.Length <= 160 && row.Value >= 0
                && identities.Add((row.DataType, row.ParamsKey)));
        }

        public static long Read(OfflinePlayerProgress player, BlackboardDataKey key)
        {
            if (player == null) throw new ArgumentNullException(nameof(player));
            if (key == null) throw new ArgumentNullException(nameof(key));
            var row = player.CharacterProperties.CumulativeCounters.FirstOrDefault(value =>
                value.DataType == (int)key.BlackboardDataType && value.ParamsKey == key.ParamsKey);
            return row?.Value ?? 0;
        }

        public static void Add(OfflinePlayerProgress player, BlackboardDataKey key, long amount)
        {
            if (amount < 0) throw new ArgumentOutOfRangeException(nameof(amount));
            if (amount != 0) Set(player, key, checked(Read(player, key) + amount));
        }

        public static void Set(OfflinePlayerProgress player, BlackboardDataKey key, long value)
        {
            if (value < 0) throw new ArgumentOutOfRangeException(nameof(value));
            if (key == null || key.BlackboardDataType == BlackboardDataType.None
                || !Enum.IsDefined(typeof(BlackboardDataType), key.BlackboardDataType)
                || string.IsNullOrEmpty(key.ParamsKey) || key.ParamsKey.Length > 160)
                throw new ArgumentException("Invalid original cumulative key.", nameof(key));
            var records = player.CharacterProperties.CumulativeCounters;
            var row = records.FirstOrDefault(item => item.DataType == (int)key.BlackboardDataType && item.ParamsKey == key.ParamsKey);
            if (row != null) { row.Value = value; return; }
            if (value == 0) return;
            if (records.Count >= 20000) throw new InvalidOperationException("Cumulative record limit exceeded.");
            records.Add(new OfflineCumulativeCounter { DataType = (int)key.BlackboardDataType, ParamsKey = key.ParamsKey, Value = value });
        }

        public static void RecordItemObtained(OfflinePlayerProgress player, int itemId, long count, SourceOperate? source)
        {
            Add(player, new BlackboardDataKeyGetItem(itemId, null), count);
            if (source.HasValue) Add(player, new BlackboardDataKeyGetItem(itemId, source), count);
        }

        internal static bool CanRecordInventory(OfflinePlayerProgress player, int itemId, long count, SourceOperate? source, bool cost)
        {
            var keys = new List<BlackboardDataKey>();
            keys.Add(cost ? (BlackboardDataKey)new BlackboardDataKeyCostItem(itemId, null) : new BlackboardDataKeyGetItem(itemId, null));
            if (source.HasValue) keys.Add(cost ? (BlackboardDataKey)new BlackboardDataKeyCostItem(itemId, source) : new BlackboardDataKeyGetItem(itemId, source));
            int added = 0;
            foreach (var key in keys)
            {
                long current = Read(player, key);
                if (count < 0 || current < 0 || long.MaxValue - current < count) return false;
                if (!player.CharacterProperties.CumulativeCounters.Any(row => row.DataType == (int)key.BlackboardDataType && row.ParamsKey == key.ParamsKey)) added++;
            }
            return player.CharacterProperties.CumulativeCounters.Count + added <= 20000;
        }

        public static void RecordItemCost(OfflinePlayerProgress player, int itemId, long count, SourceOperate? source)
        {
            Add(player, new BlackboardDataKeyCostItem(itemId, null), count);
            if (source.HasValue) Add(player, new BlackboardDataKeyCostItem(itemId, source), count);
        }
    }

    public sealed class OfflineTreasureTaskPlayer : ITreasureTaskPlayer
    {
        private readonly Func<OfflinePlayerProgress> player;
        public OfflineTreasureTaskPlayer(Func<OfflinePlayerProgress> player)
        { this.player = player ?? throw new ArgumentNullException(nameof(player)); }
        public T GetBlackboardDataValue<T>(BlackboardDataKey key)
        {
            if (typeof(T) != typeof(long)) throw new NotSupportedException("Treasure task queries require the original long counters.");
            var current = player();
            // This existing producer owns the complete collected total, so old saves need no inferred backfill.
            if (key is BlackboardDataKeyGetItem obtained && obtained.SourceOperate == SourceOperate.FruitTree)
                return (T)(object)current.FruitTree.TotalCollected;
            return (T)(object)OfflineCumulativeCounters.Read(current, key);
        }
    }
}
