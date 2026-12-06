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
public static class ConditionNoticeFactory
{
	public static IConditionNotice Create(IHomeNoticeServices services, IHomeNoticeCondition condition)
	{
		switch (condition.Type)
		{
		case ConditionType.RegisteredDays:
			return new RegisterDaysNotice(services, condition);
		case ConditionType.SubRank:
			return new SubRankNotice(services, condition);
		case ConditionType.MaxProfessionRank:
			return new MaxProfessionRankNotice(services, condition);
		case ConditionType.CompositeAnd:
			return new CompositeAndNotice(services, condition);
		case ConditionType.CompositeOr:
			return new CompositeOrNotice(services, condition);
		case ConditionType.HasItemType:
			return new HasItemTypeNotice(services, condition);
		case ConditionType.Level:
			return new ConditionNotice<IHomeNoticeCondition>(services, condition);
		case ConditionType.PlayerRankAtServerRank:
			return new PlayerRankAtServerRankNotice(services, condition);
		case ConditionType.Rank:
			return new PlayerRankConditionNotice(services, condition);
		default:
		{
			services.UnsupportedCondition(condition.Type);
			return null;
		}
		}
	}
}
}
