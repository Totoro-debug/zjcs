using System;
using System.Collections.Generic;

namespace Zjcs.Official.ItemSources
{
    public sealed class NationShopSourceLevel { public int ShopId; }
    public sealed class NationShopSourceShop { public List<int> FixedGoodsList; }
    public sealed class NationShopSourceGoods { public int Id, ItemId; public long Inventory, TotalBuyCountLimit; }
    public sealed class NationShopSourceRuntimeGoods { public NationShopSourceGoods Info; public long Inventory; public int ShopId, GoodId; }
    public sealed class NationShopSourceRecord { public Dictionary<int, long> BuyCounts = new Dictionary<int, long>(); }
    public interface INationShopSourcePlayerShops
    {
        IReadOnlyDictionary<int, NationShopSourceRecord> ShopRecordManager { get; }
        long GetShopGoodsTotalBuyCount(NationShopSourceRuntimeGoods goods);
        bool TryGetItemShopGoodsDataByShopId(int shopId, int itemId, bool inventoryLimit, out NationShopSourceRuntimeGoods result);
    }
    public interface INationShopSourcePlayer
    {
        bool IsMapAccessible(int mapClassId);
        INationShopSourcePlayerShops PlayerShop { get; }
        bool IsShopGoodsSoldOut(NationShopSourceRuntimeGoods goods);
    }
    public interface INationShopSourceTables
    {
        IReadOnlyDictionary<int, NationShopSourceLevel> GetLevelInfos(int groupId);
        NationShopSourceShop GetShop(int shopId);
        NationShopSourceGoods GetGoods(int goodsId);
    }
}
