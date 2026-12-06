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
public class MaxProfessionRankNotice : ConditionNotice<IHomeNoticeCondition>
{
	public MaxProfessionRankNotice(IHomeNoticeServices services, IHomeNoticeCondition condition)
		: base(services, condition)
	{
	}

	protected override void UpdateText()
	{
		SetNoticeTxt($"home_notice_{Condition.Type}_ui");
	}

	public override string MessageTip()
	{
		return Services.Text($"home_notice_{Condition.Type}_tip");
	}
}
}
