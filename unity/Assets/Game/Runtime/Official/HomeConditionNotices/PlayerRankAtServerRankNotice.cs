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
public class PlayerRankAtServerRankNotice : ConditionNotice<IHomeNoticeCondition>
{
	public PlayerRankAtServerRankNotice(IHomeNoticeServices services, IHomeNoticeCondition condition)
		: base(services, condition)
	{
	}

	protected override void UpdateText()
	{
		SetNoticeTxt($"home_notice_{Condition.Type}_ui", Services.CultureTextArg(HomeNoticeLanguage.EnumKey(Services.MyPlanesRank)));
	}

	public override string MessageTip()
	{
		return Services.Format($"home_notice_{Condition.Type}_tip", Services.CultureTextArg(HomeNoticeLanguage.EnumKey(Services.MyPlanesRank)));
	}
}
}
