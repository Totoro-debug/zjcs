using System;
using System.Collections.Generic;

namespace Zjcs.Official.ItemSources
{
    // Explicit boundaries of the original ordinary-source handlers. Implementers
    // supply the real profile and parsers; these ports never decide availability.
    public interface IItemSourceMapPlayer
    {
        bool IsFunctionLimit(ItemSourceFunctionType type, int key = 0);
        bool IsMapAccessible(int mapClassId);
        bool TryGetMapRegionVisibilityList(int mapClassId, out List<ItemSourceMapRegionStatus> visibility);
    }
    public interface IItemSourceOrdinaryPlayer : IItemSourcePlayer, IItemSourceMapPlayer
    {
        int Level { get; }
        int SubRank { get; }
    }
    public interface IItemSourceDescribedCondition : IItemSourceCondition
    {
        string GetUnLockDesc(IItemSourcePlayer player);
    }
    public interface IItemSourceConfigAgent
    {
        // The source object retains its identity, including duplicate config rows.
        bool TryGetSourceParam(ItemSourceData source, out string parameter);
    }
    public sealed class ItemSourceQuickBuyInfo { public IItemSourceDescribedCondition Condition; }
    public sealed class ItemSourceFunctionLimitInfo { public IItemSourceDescribedCondition Condition; }
    public sealed class ItemSourceMapAreaData { public int MapClassId; public List<int> Areas; }
    public sealed class ItemSourceMapLocationData
    {
        public List<ItemSourceMapAreaData> AreaDatas;
        public List<int> RuleIds;
    }
    public sealed class ItemSourceRewardDataHub
    {
        readonly Dictionary<ItemSourceConditionDataType, long> values = new Dictionary<ItemSourceConditionDataType, long>();
        public IItemSourcePlayer Player { get; }
        public IReadOnlyDictionary<ItemSourceConditionDataType, long> Values => values;
        public ItemSourceRewardDataHub(IItemSourcePlayer player) { Player = player ?? throw new ArgumentNullException(nameof(player)); }
        public void Supply(ItemSourceConditionDataType type, long value) => values[type] = value;
    }
    public interface IItemSourceMapTables
    {
        ItemSourceMapLocationData GetLocationInfos(int itemId);
        int MapCompareToAndReturnOrder(int currentMap, int currentOrder, int targetMap, out int targetOrder);
        ItemSourceRegionInfo GetByArea(int mapClassId, int area);
        IEnumerable<KeyValuePair<int, double>> GetRewardItemsAndProbabilities(int ruleId, ItemSourceRewardDataHub data);
    }
    public interface IItemSourceOrdinaryTables : IItemSourceTables
    {
        int BagualuItemId { get; }
        ItemSourceQuickBuyInfo GetQuickBuy(int itemId);
        bool TryGetConfigAgent(ItemSourceType sourceType, out IItemSourceConfigAgent agent);
        ItemSourceFunctionLimitInfo GetFunctionLimit(ItemSourceFunctionType type, int key = 0);
        int GetUnlockDungeonHighestLevel(IItemSourcePlayer player, ItemSourceMaterialDungeonType type, out int unlockStageId);
        Dictionary<int, long> GetMergeMaterials(int itemId, long count);
        bool CanGetItem(int itemId, IItemSourcePlayer player, int safeNum);
        IItemSourceMapTables Maps { get; }
    }
}
