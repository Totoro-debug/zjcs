using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {



public abstract class ItemSourceChestGachaHandler : ItemSourceHandler
{
        public ItemSourceChestGachaHandler(IItemSourceTables tables):base(tables){}

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		int chestGachaItemId = Tables.ChestGachaItemId;
		ItemSourceFurnitureInfo furnitureInfo = Tables.GetFurniture(chestGachaItemId);
		bool sourceResult;
		if (furnitureInfo == null)
		{

			Tables.ReportError("IsSourceLimited");
			unLockDescInfo.LimitCode = ItemSourceLimitCode.ChestGacha;
			return true;
		}
		bool flag = !player.HasItem(furnitureInfo.ClassId, 1L);
		unLockDescInfo.LimitCode = (flag ? ItemSourceLimitCode.ChestGacha : ItemSourceLimitCode.None);
		if (!flag)
		{
			IItemSourceGachaTable treasureGachaInfoParser = Tables.Gachas;
			foreach (int item in treasureGachaInfoParser.GetGachaIdsByTreasureId(sourceData.ItemId))
			{
				if (treasureGachaInfoParser.IsConditionMet(item, player))
				{
					sourceResult = false;
					return sourceResult;
				}
			}
			unLockDescInfo.LimitCode = ItemSourceLimitCode.ChestGacha;
			return true;
		}
		return flag;
	}
}

}
