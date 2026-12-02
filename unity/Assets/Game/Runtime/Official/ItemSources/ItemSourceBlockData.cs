using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public class ItemSourceBlockData : ItemSourceData
{
	public IItemSourceCondition BlockCondition { get; private set; }

	public ItemSourceBlockData(int itemId, ItemSourceType sourceType, IItemSourceCondition blockCondition)
		: base(itemId, sourceType)
	{
		BlockCondition = blockCondition;
	}

	public override bool IsHide(IItemSourcePlayer player)
	{
		if (!base.IsHide(player))
		{
			return BlockCondition.IsMet(player);
		}
		return true;
	}
}

}
