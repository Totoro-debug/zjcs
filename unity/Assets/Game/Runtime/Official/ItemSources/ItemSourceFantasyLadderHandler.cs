using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{


public class ItemSourceFantasyLadderHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceFantasyLadderHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.FantasyLadder;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		if (((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(ItemSourceFunctionType.DemonBattlefield))
		{
			ItemSourceFunctionLimitInfo functionLimitInfo = Original.GetFunctionLimit(ItemSourceFunctionType.DemonBattlefield);
			unLockDescInfo.LimitCode = ItemSourceLimitCode.FantasyLadder;
			unLockDescInfo.UnLockDesc = functionLimitInfo.Condition.GetUnLockDesc(player);
			return true;
		}
		return false;
	}
}

}
