using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{



public class ItemSourceItemMergeHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceItemMergeHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.ItemMerge;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		Original.GetFurniture(Original.BagualuItemId);
		if (((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(ItemSourceFunctionType.Bagualu))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.HasNotBagualu;
			return true;
		}
		if (((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(ItemSourceFunctionType.ItemMerge, sourceData.ItemId))
		{
			ItemSourceFunctionLimitInfo functionLimitInfo = Original.GetFunctionLimit(ItemSourceFunctionType.ItemMerge, sourceData.ItemId);
			unLockDescInfo.LimitCode = ItemSourceLimitCode.ItemMerge;
			unLockDescInfo.UnLockDesc = functionLimitInfo.Condition.GetUnLockDesc(player);
			return true;
		}
		return false;
	}

	public override bool CanGet(ItemSourceData sourceData, IItemSourcePlayer player, int safeNum)
	{
		if (!base.CanGet(sourceData, player, safeNum))
		{
			return false;
		}
		Dictionary<int, long> materials = Original.GetMergeMaterials(sourceData.ItemId, 1L);
		bool sourceResult;
		if (materials == null)
		{

			Tables.ReportError("CanGet");
			return false;
		}
		foreach (int key in materials.Keys)
		{
			if (!Original.CanGetItem(key, player, safeNum))
			{
				sourceResult = false;
				return sourceResult;
			}
		}
		return true;
	}
}

}
