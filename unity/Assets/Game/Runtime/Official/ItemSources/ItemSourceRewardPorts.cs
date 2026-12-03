using System.Collections.Generic;

namespace Zjcs.Official.ItemSources
{
    // Original parser boundaries. Rule selection and package construction use
    // the caller's data hub; this module performs no random draw or save write.
    public sealed class ItemSourceRewardItem
    {
        public int ClassId;
        public int ItemType;
    }
    public sealed class ItemSourceRewardRule
    {
        public List<int> IdList;
        public List<int> WeightList;
    }
    public interface IItemSourceRewardFilter
    {
        bool CheckValid(ItemSourceRewardItem item);
    }
    public interface IItemSourceRewardTables
    {
        ItemSourceRewardRule Get(int ruleId, ItemSourceRewardDataHub hub);
        ItemSourceRewardItem GetItem(int itemId);
        ItemSourceRewardSelector<ItemSourceRewardItem> GetItemListByPackage(int packageId, ItemSourceRewardDataHub hub);
        void ReportError(string method);
    }
}
