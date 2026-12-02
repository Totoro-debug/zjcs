using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public class ItemSourceNavigateHandler : ItemSourceHandler
{
        public ItemSourceNavigateHandler(IItemSourceTables tables):base(tables){}

	public override ItemSourceType SourceType => ItemSourceType.Navigate;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		return false;
	}
}

}
