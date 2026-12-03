using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{



public class ItemSourceMapResourceHandler : ItemSourceHandler
{
        readonly IItemSourceOrdinaryTables Original;
        public ItemSourceMapResourceHandler(IItemSourceOrdinaryTables tables) : base(tables) { Original = tables; }

	public override ItemSourceType SourceType => ItemSourceType.MapResource;

	public override bool IsSourceLimited(ItemSourceData sourceData, IItemSourcePlayer player, out ItemSourceUnLockDescInfo unLockDescInfo)
	{
		unLockDescInfo = default;
		ItemSourceMapLocationData locationInfos = Original.Maps.GetLocationInfos(sourceData.ItemId);
		if (!TryGetMaxMapClassId(locationInfos.AreaDatas, player, out var maxMapClassId))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.MapResource;
			return true;
		}
		if (maxMapClassId < 0 || !((IItemSourceOrdinaryPlayer)player).IsMapAccessible(maxMapClassId) || ((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(ItemSourceFunctionType.Map, maxMapClassId))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.MapResource;
			return true;
		}
		int itemId = sourceData.ItemId;
		List<int> ruleIds = Original.Maps.GetLocationInfos(itemId).RuleIds;
		ItemSourceRewardDataHub dataHub = new ItemSourceRewardDataHub(player);
		dataHub.Supply(ItemSourceConditionDataType.PlayerLevel, ((IItemSourceOrdinaryPlayer)player).Level);
		dataHub.Supply(ItemSourceConditionDataType.PlayerSubRank, (long)((IItemSourceOrdinaryPlayer)player).SubRank);
		dataHub.Supply(ItemSourceConditionDataType.PlayerMapClassId, maxMapClassId);
		if (!CanReward(ruleIds, dataHub, itemId))
		{
			unLockDescInfo.LimitCode = ItemSourceLimitCode.MapResourceDropLocked;
			return true;
		}
		return false;
		bool CanReward(List<int> list, ItemSourceRewardDataHub dataHub2, int num3)
		{
			if (list == null || list.Count == 0)
			{
				return false;
			}
			IItemSourceMapTables rewardRuleInfoParser = Original.Maps;
			foreach (int item in list)
			{
				foreach (var (num, num2) in rewardRuleInfoParser.GetRewardItemsAndProbabilities(item, dataHub2))
				{
					if (num == num3 && num2 > 0.0)
					{
						return true;
					}
				}
			}
			return false;
		}
	}

	private bool TryGetMaxMapClassId(List<ItemSourceMapAreaData> itemMapLocationDatas, IItemSourcePlayer player, out int maxMapClassId)
	{
		bool flag = false;
		maxMapClassId = -1;
		int curMapOrder = 0;
		int tgtMapOrder = 0;
		foreach (ItemSourceMapAreaData itemMapLocationData in itemMapLocationDatas)
		{
			if (flag && Original.Maps.MapCompareToAndReturnOrder(maxMapClassId, curMapOrder, itemMapLocationData.MapClassId, out tgtMapOrder) >= 0)
			{
				continue;
			}
			int mapClassId = itemMapLocationData.MapClassId;
			if (!((IItemSourceOrdinaryPlayer)player).IsMapAccessible(mapClassId) || ((IItemSourceOrdinaryPlayer)player).IsFunctionLimit(ItemSourceFunctionType.Map, itemMapLocationData.MapClassId) || !((IItemSourceOrdinaryPlayer)player).TryGetMapRegionVisibilityList(mapClassId, out var list) || list == null || !list.Contains(ItemSourceMapRegionStatus.Public))
			{
				continue;
			}
			if (itemMapLocationData.Areas.Count == 0)
			{
				curMapOrder = tgtMapOrder;
				maxMapClassId = mapClassId;
				flag = true;
				break;
			}
			IItemSourceMapTables mapRegionInfoParser = Original.Maps;
			foreach (int area in itemMapLocationData.Areas)
			{
				ItemSourceRegionInfo byArea = mapRegionInfoParser.GetByArea(itemMapLocationData.MapClassId, area);
				if (list[byArea.Region] == ItemSourceMapRegionStatus.Public)
				{
					curMapOrder = tgtMapOrder;
					maxMapClassId = mapClassId;
					flag = true;
					break;
				}
			}
		}
		return flag;
	}
}

}
