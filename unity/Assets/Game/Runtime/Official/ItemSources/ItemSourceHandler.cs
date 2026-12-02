using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public abstract class ItemSourceHandler
{
        protected readonly IItemSourceTables Tables;
        protected ItemSourceHandler(IItemSourceTables tables) { Tables=tables??throw new ArgumentNullException(nameof(tables)); }

	public abstract ItemSourceType SourceType { get; }

	public abstract bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo);

	public virtual bool CanGet(ItemSourceData sourceData, IItemSourcePlayer player, int safeNum)
	{
		ItemSourceUnLockDescInfo unLockDescInfo;
		return !IsSourceLimited(sourceData, player, out unLockDescInfo);
	}
}

}
