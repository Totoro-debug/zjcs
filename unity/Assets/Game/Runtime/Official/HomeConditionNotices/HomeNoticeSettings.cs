// Selected original notice control flow; see its source receipt.
using System;
using System.Collections.Generic;
using Zjcs.Official.HomeFurniture;
using ConditionType = Zjcs.Official.HomeConditions.HomeConditionRules.ConditionType;
using ItemType = Zjcs.Official.HomeConditions.HomeConditionRules.ItemType;
using Rank = Zjcs.Official.HomeConditions.HomeConditionRules.Rank;
using SubRank = Zjcs.Official.HomeConditions.HomeConditionRules.SubRank;
namespace Zjcs.Official.HomeConditionNotices
{
public sealed class HomeNoticeSettings
{
readonly List<ConditionType> mHomeNoticeSortList;
public HomeNoticeSettings(IEnumerable<ConditionType> order) { mHomeNoticeSortList = new List<ConditionType>(order); }
	public int GetHomeNoticeSortOrder(ConditionType conditionType)
	{
		int i = 0;
		for (int count = mHomeNoticeSortList.Count; i < count; i++)
		{
			if (mHomeNoticeSortList[i] == conditionType)
			{
				return i;
			}
		}
		return int.MaxValue;
	}

}
}
