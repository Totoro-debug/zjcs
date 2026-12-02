using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public class ItemSourceData
{
	public int ItemId;

	public ItemSourceType SourceType;

	public ItemSourceData(int itemId, ItemSourceType sourceType)
	{
		SourceType = sourceType;
		ItemId = itemId;
	}

	public virtual bool IsHide(IItemSourcePlayer player)
	{
		return false;
	}
}

}
