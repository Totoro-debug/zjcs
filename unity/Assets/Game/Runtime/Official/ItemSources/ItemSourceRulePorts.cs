using System;
using System.Collections.Generic;

namespace Zjcs.Official.ItemSources
{
    public interface IItemSourcePlayer
    {
        bool HasItem(int itemId, long count);
        bool RegionIsActived(int mapClassId, int region);
        bool IsArenaFunctionLimited { get; }
        int ArenaAwardSeasonId { get; }
    }
    public interface IItemSourceCondition { bool IsMet(IItemSourcePlayer player); }
    public interface IItemSourceGachaTable
    {
        IEnumerable<int> GetGachaIdsByTreasureId(int itemId);
        bool IsConditionMet(int gachaId, IItemSourcePlayer player);
    }
    public interface IItemSourceTables
    {
        int ChestGachaItemId { get; }
        ItemSourceFurnitureInfo GetFurniture(int itemId);
        ItemSourceRegionInfo GetRegionByDropItemId(int itemId);
        IItemSourceGachaTable Gachas { get; }
        ArenaSeasonLimitedTreasureInfoParser Arena { get; }
        void ReportError(string method);
    }
    public sealed class ItemSourceFurnitureInfo { public int ClassId; }
    public sealed class ItemSourceRegionInfo { public int ClassId, Region, Order; }
    public sealed class ItemSourceTreasureInfo { public int ClassId, TreasurePieceId; }
    public sealed class ArenaSeasonLimitedTreasureInfo
    {
        public int SeasonInterval;
        public Dictionary<ArenaSeasonAwardSlot,int> SlotItemIds;
    }
    public struct ItemSourceUnLockDescInfo
    {
        public ItemSourceLimitCode LimitCode;
        public string UnLockDesc;
        public object[] Args;
    }
    public sealed class ItemSourceRules
    {
        readonly Dictionary<ItemSourceType,ItemSourceHandler> handlers = new Dictionary<ItemSourceType,ItemSourceHandler>();
        public ItemSourceRules(IItemSourceTables tables)
        {
            if (tables == null) throw new ArgumentNullException(nameof(tables));
            foreach (var handler in new ItemSourceHandler[] {
                new ItemSourcePreciousChestGachaHandler(tables),new ItemSourceElementChestGachaHandler(tables),
                new ItemSourceWorldExploreTreasureHandler(tables),new ItemSourceArenaSeasonLimitedTreasureHandler(tables),
                new ItemSourceNavigateHandler(tables) }) handlers.Add(handler.SourceType,handler);
            if (tables is IItemSourceOrdinaryTables ordinary)
                foreach (var handler in new ItemSourceHandler[] {
                    new ItemSourceQuickBuyHandler(ordinary), new ItemSourceFurnitureHangUpHandler(ordinary),
                    new ItemSourceDelegateTaskHandler(ordinary), new ItemSourceNormalMaterialHandler(ordinary),
                    new ItemSourceItemMergeHandler(ordinary), new ItemSourceFantasyLadderHandler(ordinary),
                    new ItemSourceMapResourceHandler(ordinary) }) handlers.Add(handler.SourceType, handler);
        }
        public bool IsSourceLimited(ItemSourceData data,IItemSourcePlayer player,out ItemSourceUnLockDescInfo reason)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            if (player == null) throw new ArgumentNullException(nameof(player));
            if (!handlers.TryGetValue(data.SourceType,out var handler))
                throw new KeyNotFoundException("Bind the original source handler before exposing " + data.SourceType);
            return handler.IsSourceLimited(data,player,out reason);
        }
        public bool CanGet(ItemSourceData data, IItemSourcePlayer player, int safeNum)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            if (player == null) throw new ArgumentNullException(nameof(player));
            if (!handlers.TryGetValue(data.SourceType, out var handler))
                throw new KeyNotFoundException("Bind the original source handler before exposing " + data.SourceType);
            return handler.CanGet(data, player, safeNum);
        }
    }
    internal static class CollectionExtensions
    {
        public static TValue GetValueOrDefault<TKey,TValue>(IReadOnlyDictionary<TKey,TValue> values,TKey key)
        { values.TryGetValue(key,out var value); return value; }
    }
}
