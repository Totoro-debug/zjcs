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
public sealed class HomeNoticeConditionParser
{
	public void Expand(IHomeNoticeCondition condition, List<IHomeNoticeCondition> result)
	{
		if (condition.IsComposite)
		{
			List<IHomeNoticeCondition> conditions = condition.GetConditions();
			for (int i = 0; i < conditions.Count; i++)
			{
				Expand(conditions[i], result);
			}
		}
		else
		{
			result.Add(condition);
		}
	}

	public void Distinct(List<IHomeNoticeCondition> list)
	{
		if (list == null || list.Count == 0)
		{
			return;
		}
		HashSet<ConditionType> hashSet = new HashSet<ConditionType>();
		int num = -1;
		int count = list.Count;
		for (int i = 0; i < count; i++)
		{
			IHomeNoticeCondition condition = list[i];
			ConditionType type = condition.Type;
			if (hashSet.Add(type))
			{
				num++;
				if (num != i)
				{
					list[num] = condition;
				}
			}
		}
		if (num < count - 1)
		{
			list.RemoveRange(num + 1, count - 1 - num);
		}
	}

}
}
