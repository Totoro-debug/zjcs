using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public class ItemSourcePreciousChestGachaHandler : ItemSourceChestGachaHandler
{
        public ItemSourcePreciousChestGachaHandler(IItemSourceTables tables):base(tables){}

	public override ItemSourceType SourceType => ItemSourceType.PreciousChestGacha;
}

}
