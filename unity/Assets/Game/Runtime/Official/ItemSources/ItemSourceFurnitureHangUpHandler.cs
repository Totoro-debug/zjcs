using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{



public class ItemSourceFurnitureHangUpHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceFurnitureHangUpHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.FurnitureHangUp;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		if (!Original.TryGetConfigAgent(SourceType, out IItemSourceConfigAgent agent))
		{

			Tables.ReportError("IsSourceLimited");
			return false;
		}
		if (!agent.TryGetSourceParam(sourceData, out var param))
		{

			Tables.ReportError("IsSourceLimited");
			return false;
		}
		int itemId = int.Parse(param);
		if (!player.HasItem(itemId, 1L))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.FurnitureHangUp;
			return true;
		}
		return false;
	}
}

}
