using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {
public sealed class NationShopSourceData {
    public readonly int ItemId, MapClass, LoEntityId, ShopLevelGroupId;
    internal readonly NationShopSourceScope Scope;
    public NationShopSourceData(int itemId,int map,int entity,int group,NationShopSourceScope scope) {
        ItemId=itemId; MapClass=map; LoEntityId=entity; ShopLevelGroupId=group;
        Scope=scope??throw new ArgumentNullException(nameof(scope));
    }
public bool IsHide(INationShopSourcePlayer player)
	{
		if (player == null)
		{
			return true;
		}
		Scope.EnsureVisibleBuffer(player, ItemId);
		if (Scope.Visible.Contains(this))
		{
			return false;
		}
		return true;
	}
internal bool IsMapAccessible(INationShopSourcePlayer player)
	{
		return player.IsMapAccessible(MapClass);
	}
internal bool IsSoldOut(INationShopSourcePlayer player)
	{
		if (ShopLevelGroupId < 0)
		{
			return false;
		}
		IReadOnlyDictionary<int, NationShopSourceLevel> levelInfos = Scope.Tables.GetLevelInfos(ShopLevelGroupId);
		if (levelInfos == null)
		{
			return false;
		}
		
		
		bool result = false;
		foreach (NationShopSourceLevel value in levelInfos.Values)
		{
			NationShopSourceShop shopInfo = Scope.Tables.GetShop(value.ShopId);
			if (shopInfo == null || shopInfo.FixedGoodsList == null)
			{
				continue;
			}
			foreach (int fixedGoods in shopInfo.FixedGoodsList)
			{
				NationShopSourceGoods shopGoodsInfo = Scope.Tables.GetGoods(fixedGoods);
				if (shopGoodsInfo == null || shopGoodsInfo.ItemId != ItemId)
				{
					continue;
				}
				result = true;
				if (player.PlayerShop.TryGetItemShopGoodsDataByShopId(value.ShopId, ItemId, inventoryLimit: false, out var result2))
				{
					if (!player.IsShopGoodsSoldOut(result2))
					{
						return false;
					}
					break;
				}
				if (!IsShopGoodsInfoSoldOut(player, value.ShopId, shopGoodsInfo))
				{
					return false;
				}
			}
		}
		return result;
	}
private static bool IsShopGoodsInfoSoldOut(INationShopSourcePlayer player, int shopId, NationShopSourceGoods goodsInfo)
	{
		if (goodsInfo.Inventory == -1 && goodsInfo.TotalBuyCountLimit == -1)
		{
			return false;
		}
		long value = 0L;
		if (player.PlayerShop.ShopRecordManager.TryGetValue(shopId, out var obj))
		{
			obj.BuyCounts.TryGetValue(goodsInfo.Id, out value);
		}
		if (goodsInfo.TotalBuyCountLimit > 0)
		{
			return value >= goodsInfo.TotalBuyCountLimit;
		}
		return value >= goodsInfo.Inventory;
	}
}
public sealed class NationShopSourceScope {
    internal readonly INationShopSourceTables Tables;
    internal readonly HashSet<NationShopSourceData> Visible=new HashSet<NationShopSourceData>();
    readonly Func<int> Frame;
    readonly int MaxShowCount;
    readonly Func<int,IReadOnlyList<NationShopSourceData>> Ordered;
    int sVisibleCacheFrame=-1, sVisibleCacheItemId=int.MinValue;
    public NationShopSourceScope(INationShopSourceTables tables,int max,Func<int> frame,Func<int,IReadOnlyList<NationShopSourceData>> ordered) {
        Tables=tables??throw new ArgumentNullException(nameof(tables)); MaxShowCount=max;
        Frame=frame??throw new ArgumentNullException(nameof(frame)); Ordered=ordered??throw new ArgumentNullException(nameof(ordered));
    }
    bool TryGetOrderedSources(int item,out IReadOnlyList<NationShopSourceData> sources) {
        sources=Ordered(item); return sources!=null&&sources.Count>0;
    }
internal void EnsureVisibleBuffer(INationShopSourcePlayer player, int itemId)
	{
		int frameCount = Frame();
		if (sVisibleCacheFrame == frameCount && sVisibleCacheItemId == itemId)
		{
			return;
		}
		Visible.Clear();
		sVisibleCacheFrame = frameCount;
		sVisibleCacheItemId = itemId;
		if (!TryGetOrderedSources(itemId, out var sources))
		{
			return;
		}
		int nationShopItemSourceMaxShowCount = MaxShowCount;
		for (int i = 0; i < sources.Count; i++)
		{
			if (Visible.Count >= nationShopItemSourceMaxShowCount)
			{
				break;
			}
			NationShopSourceData nationShopItemSourceData = sources[i];
			if (nationShopItemSourceData.IsMapAccessible(player) && !nationShopItemSourceData.IsSoldOut(player))
			{
				Visible.Add(nationShopItemSourceData);
			}
		}
	}
}
public static class NationShopSourceStock {
public static bool IsSoldOut(INationShopSourcePlayer player, NationShopSourceRuntimeGoods shopData)
	{
		if (shopData.Inventory == -1 && shopData.Info.TotalBuyCountLimit == -1)
		{
			return false;
		}
		if (shopData.Info.TotalBuyCountLimit > 0)
		{
			return player.PlayerShop.GetShopGoodsTotalBuyCount(shopData) >= shopData.Info.TotalBuyCountLimit;
		}
		return shopData.Inventory <= 0;
	}
}
}
