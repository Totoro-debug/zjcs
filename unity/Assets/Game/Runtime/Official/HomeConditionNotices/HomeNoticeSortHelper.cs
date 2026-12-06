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
public static class HomeNoticeSortHelper
{
	public static int Sort(HomeNoticeSettings homeSettings, IConditionNotice a, IConditionNotice b)
	{
		return homeSettings.GetHomeNoticeSortOrder(a.ConditionType).CompareTo(homeSettings.GetHomeNoticeSortOrder(b.ConditionType));
	}
}
}
