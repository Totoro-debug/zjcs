using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{



public class ItemSourceQuickBuyHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceQuickBuyHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.QuickBuy;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		ItemSourceQuickBuyInfo quickBuyInfo = Original.GetQuickBuy(sourceData.ItemId);
		if (quickBuyInfo == null)
		{

			Tables.ReportError("IsSourceLimited");
			unLockDescInfo.LimitCode = ItemSourceLimitCode.QuickBuyConfigError;
			return true;
		}
		if (quickBuyInfo.Condition != null && !quickBuyInfo.Condition.IsMet(player))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.QuickBuyConditionNotMet;
			unLockDescInfo.UnLockDesc = quickBuyInfo.Condition.GetUnLockDesc(player);
			return true;
		}
		unLockDescInfo.LimitCode = ItemSourceLimitCode.None;
		return false;
	}
}

}
