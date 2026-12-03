using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{
    public sealed class ItemSourceMapQueries
    {
        readonly IItemSourceMapTables maps;
        readonly IItemSourceMapPlayer player;
        public ItemSourceMapQueries(IItemSourceMapTables maps, IItemSourceMapPlayer player)
        {
            this.maps = maps ?? throw new ArgumentNullException(nameof(maps));
            this.player = player ?? throw new ArgumentNullException(nameof(player));
        }
        bool IsMapAccessible(int map) => player.IsMapAccessible(map);
        bool TryGetMapRegionVisibilityList(int map, out List<ItemSourceMapRegionStatus> visibility)
            => player.TryGetMapRegionVisibilityList(map, out visibility);
        bool TryGetMapRegionStatusList(int map, out List<ItemSourceMapRegionStatus> visibility)
            => player.TryGetMapRegionVisibilityList(map, out visibility);
public bool TryFindItemMapAndAreaInfo(List<ItemSourceMapAreaData> itemMapLocationDatas, out (int mapClassId, List<int> areaList) result)
	{
		int num = 0;
		int curMapOrder = -1;
		List<int> item = null;
		bool result2 = false;
		foreach (ItemSourceMapAreaData itemMapLocationData in itemMapLocationDatas)
		{
			if (IsMapAccessible(itemMapLocationData.MapClassId) && TryGetMapRegionVisibilityList(itemMapLocationData.MapClassId, out var list) && list != null && list.Contains(ItemSourceMapRegionStatus.Public))
			{
				bool flag = TryGetMaxPublicArea(itemMapLocationData.MapClassId, itemMapLocationData.Areas, out var result3) || itemMapLocationData.Areas.Count == 0;
				if ((maps.MapCompareToAndReturnOrder(num, curMapOrder, itemMapLocationData.MapClassId, out var tgtMapOrder) < 0) & flag)
				{
					num = itemMapLocationData.MapClassId;
					curMapOrder = tgtMapOrder;
					item = result3;
					result2 = true;
				}
			}
		}
		result = (mapClassId: num, areaList: item);
		return result2;
	}
public bool TryGetMaxPublicArea(int mapClassId, List<int> areaList, out List<int> result)
	{
		result = new List<int>();
		IItemSourceMapTables mapRegionInfoParser = maps;
		List<(int, int)> list = new List<(int, int)>();
		foreach (int area in areaList)
		{
			ItemSourceRegionInfo byArea = mapRegionInfoParser.GetByArea(mapClassId, area);
			if (byArea != null && GetMapRegionStatus(mapClassId, byArea.Region) == ItemSourceMapRegionStatus.Public)
			{
				list.Add((byArea.Order, area));
			}
		}
		list.Sort(((int order, int area) x, (int order, int area) y) => (y.order - x.order) * 1000 + (y.area - x.area));
		foreach (var item in list)
		{
			result.Add(item.Item2);
		}
		return result.Count != 0;
	}
public bool CanGetItemFromMapLocation(ItemSourceMapLocationData itemMapLocationData)
	{
		bool flag = TryFindItemMapAndAreaInfo(itemMapLocationData.AreaDatas, out (int, List<int>) result);
		var (num, _) = result;
		return flag && IsMapAccessible(num) && !player.IsFunctionLimit(ItemSourceFunctionType.Map, num);
	}
public ItemSourceMapRegionStatus GetMapRegionStatus(int mapClassId, int curRegion)
	{
		if (curRegion < 0 || !TryGetMapRegionStatusList(mapClassId, out var list) || curRegion >= list.Count)
		{
			return ItemSourceMapRegionStatus.None;
		}
		return list[curRegion];
	}
    }
}
