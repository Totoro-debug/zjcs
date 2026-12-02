using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {



public class ItemSourceArenaSeasonLimitedTreasureHandler : ItemSourceHandler
{
        public ItemSourceArenaSeasonLimitedTreasureHandler(IItemSourceTables tables):base(tables){}

	public override ItemSourceType SourceType => ItemSourceType.ArenaSeasonLimitedTreasure;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		ArenaSeasonLimitedTreasureInfoParser arenaSeasonLimitedTreasureInfoParser = Tables.Arena;
		if (!arenaSeasonLimitedTreasureInfoParser.IsArenaSeasonBound(sourceData.ItemId))
		{

			Tables.ReportError("IsSourceLimited");
			unLockDescInfo.LimitCode = ItemSourceLimitCode.SourceNotExist;
			return true;
		}
		if (player.IsArenaFunctionLimited)
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.ArenaFunctionLimit;
			return true;
		}
		if (player.ArenaAwardSeasonId <= 0)
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.ArenaSeasonLimitedTreasure;
			return true;
		}
		int seasonInterval = arenaSeasonLimitedTreasureInfoParser.GetSeasonInterval(player.ArenaAwardSeasonId);
		if (!arenaSeasonLimitedTreasureInfoParser.IsSeasonIntervalBound(sourceData.ItemId, seasonInterval))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.ArenaSeasonLimitedTreasure;
			return true;
		}
		unLockDescInfo.LimitCode = ItemSourceLimitCode.None;
		return false;
	}
}

}
