using System; using System.Collections.Generic; using System.Linq;
namespace Zjcs.Official.ItemSources {
public sealed class ArenaSeasonLimitedTreasureInfoParser {
    private readonly Dictionary<int,ArenaSeasonLimitedTreasureInfo> configs;
    private readonly ItemSourceTreasureInfo[] treasures;
    private readonly Action<string> report;
    private readonly Dictionary<int,List<int>> mItemIdToSeasonIntervals = new Dictionary<int,List<int>>();
    private List<int> mSortedSeasonIntervals = new List<int>();
    public ArenaSeasonLimitedTreasureInfoParser(IEnumerable<ArenaSeasonLimitedTreasureInfo> rows,
        IEnumerable<ItemSourceTreasureInfo> treasures,Action<string> report) {
        configs=rows?.ToDictionary(row=>row.SeasonInterval,row=>new ArenaSeasonLimitedTreasureInfo {
            SeasonInterval=row.SeasonInterval, SlotItemIds=row.SlotItemIds==null?null:new Dictionary<ArenaSeasonAwardSlot,int>(row.SlotItemIds) });
        this.treasures=treasures?.Select(row=>new ItemSourceTreasureInfo {ClassId=row.ClassId,TreasurePieceId=row.TreasurePieceId}).ToArray()
            ??throw new ArgumentNullException(nameof(treasures));
        this.report=report??throw new ArgumentNullException(nameof(report));BuildCache();
    }
    private void ReportError(string method)=>report(method);
public int GetSeasonInterval(int seasonId)
	{
		if (mSortedSeasonIntervals.Count <= 0)
		{

			this.ReportError("GetSeasonInterval");
			return 0;
		}
		if (seasonId < 0)
		{

			this.ReportError("GetSeasonInterval");
			return mSortedSeasonIntervals[0];
		}
		int result = mSortedSeasonIntervals[0];
		foreach (int mSortedSeasonInterval in mSortedSeasonIntervals)
		{
			if (mSortedSeasonInterval > seasonId)
			{
				break;
			}
			result = mSortedSeasonInterval;
		}
		return result;
	}
public int GetSlotItemId(int seasonId, ArenaSeasonAwardSlot slot)
	{
		ArenaSeasonLimitedTreasureInfo infoBySeasonId = GetInfoBySeasonId(seasonId);
		if (infoBySeasonId?.SlotItemIds == null)
		{
			return 0;
		}
		return CollectionExtensions.GetValueOrDefault<ArenaSeasonAwardSlot, int>((IReadOnlyDictionary<ArenaSeasonAwardSlot, int>)infoBySeasonId.SlotItemIds, slot);
	}
public ArenaSeasonLimitedTreasureInfo GetInfoBySeasonId(int seasonId)
	{
		int seasonInterval = GetSeasonInterval(seasonId);
		if (configs != null && configs.TryGetValue(seasonInterval, out var value))
		{
			return value;
		}
		return null;
	}
public bool IsSeasonIntervalBound(int itemId, int seasonInterval)
	{
		if (mItemIdToSeasonIntervals.TryGetValue(itemId, out var value))
		{
			return value.Contains(seasonInterval);
		}
		return false;
	}
public bool TryGetDisplaySeasonInterval(int itemId, int curSeasonInterval, out int seasonInterval)
	{
		seasonInterval = 0;
		if (!mItemIdToSeasonIntervals.TryGetValue(itemId, out var value))
		{
			return false;
		}
		seasonInterval = value[0];
		foreach (int item in value)
		{
			if (item > curSeasonInterval)
			{
				break;
			}
			seasonInterval = item;
		}
		return true;
	}
public bool IsArenaSeasonBound(int itemId)
	{
		return mItemIdToSeasonIntervals.ContainsKey(itemId);
	}
private void BuildCache()
	{
		mItemIdToSeasonIntervals.Clear();
		mSortedSeasonIntervals = ((configs != null) ? configs.Keys.OrderBy((int seasonInterval) => seasonInterval).ToList() : new List<int>());
		if (configs == null)
		{
			return;
		}
		Dictionary<int, int> dictionary = new Dictionary<int, int>();
		ItemSourceTreasureInfo[] all = treasures;
		foreach (ItemSourceTreasureInfo treasureInfo in all)
		{
			dictionary[treasureInfo.TreasurePieceId] = treasureInfo.ClassId;
		}
		foreach (int mSortedSeasonInterval in mSortedSeasonIntervals)
		{
			if (!configs.TryGetValue(mSortedSeasonInterval, out var value) || value.SlotItemIds == null)
			{
				continue;
			}
			int valueOrDefault = CollectionExtensions.GetValueOrDefault<ArenaSeasonAwardSlot, int>((IReadOnlyDictionary<ArenaSeasonAwardSlot, int>)value.SlotItemIds, ArenaSeasonAwardSlot.LimitedTreasurePiece);
			if (valueOrDefault > 0)
			{
				AddCacheEntry(valueOrDefault, mSortedSeasonInterval);
				if (dictionary.TryGetValue(valueOrDefault, out var value2))
				{
					AddCacheEntry(value2, mSortedSeasonInterval);
				}
			}
		}
	}
private void AddCacheEntry(int itemId, int seasonInterval)
	{
		if (!mItemIdToSeasonIntervals.TryGetValue(itemId, out var value))
		{
			value = new List<int>();
			mItemIdToSeasonIntervals.Add(itemId, value);
		}
		value.Add(seasonInterval);
	}

}
}
