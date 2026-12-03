using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{


public class ItemSourceDelegateTaskHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceDelegateTaskHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.DelegateTask;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		int key = 6;
		if (((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(ItemSourceFunctionType.Task, key))
		{
			ItemSourceFunctionLimitInfo functionLimitInfo = Original.GetFunctionLimit(ItemSourceFunctionType.Task, key);
			unLockDescInfo.LimitCode = ItemSourceLimitCode.DelegateTask;
			unLockDescInfo.UnLockDesc = functionLimitInfo.Condition.GetUnLockDesc(player);
			return true;
		}
		return false;
	}
}

}
