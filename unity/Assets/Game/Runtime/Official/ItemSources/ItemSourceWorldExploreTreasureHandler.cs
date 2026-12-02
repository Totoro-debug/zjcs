using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public class ItemSourceWorldExploreTreasureHandler : ItemSourceHandler
{
        public ItemSourceWorldExploreTreasureHandler(IItemSourceTables tables):base(tables){}

	public override ItemSourceType SourceType => ItemSourceType.WorldExploreTreasure;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		ItemSourceRegionInfo infoByDropItemId = Tables.GetRegionByDropItemId(sourceData.ItemId);
		bool flag = false;
		if (infoByDropItemId != null)
		{
			flag = player.RegionIsActived(infoByDropItemId.ClassId, infoByDropItemId.Region);
		}
		unLockDescInfo.LimitCode = ((!flag) ? ItemSourceLimitCode.WorldExploreTreasure : ItemSourceLimitCode.None);
		return !flag;
	}
}

}
