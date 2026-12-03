using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{



public class ItemSourceNormalMaterialHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceNormalMaterialHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.NormalMaterial;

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
		ItemSourceMaterialDungeonType dungeonType = (ItemSourceMaterialDungeonType)int.Parse(param);
		if (Original.GetUnlockDungeonHighestLevel(player, dungeonType, out var _) <= 0)
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.NormalMaterial;
			return true;
		}
		return false;
	}
}

}
