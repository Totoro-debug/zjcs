using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {


public class ItemSourceElementChestGachaHandler : ItemSourceChestGachaHandler
{
        public ItemSourceElementChestGachaHandler(IItemSourceTables tables):base(tables){}

	public override ItemSourceType SourceType => ItemSourceType.ElementChestGacha;
}

}
