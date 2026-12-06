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
public class CompositeOrNotice : ConditionNotice<IHomeNoticeCondition>
{
	private readonly List<IConditionNotice> mConditionNoticeList = new List<IConditionNotice>();

	private IConditionNotice mConditionNotice;

	public CompositeOrNotice(IHomeNoticeServices services, IHomeNoticeCondition condition)
		: base(services, condition)
	{
		foreach (IHomeNoticeCondition condition2 in ((IHomeNoticeCondition)condition).GetConditions())
		{
			IConditionNotice conditionNotice = ConditionNoticeFactory.Create(services, condition2);
			if (conditionNotice != null)
			{
				conditionNotice.OnNoticeTxtUpdate = SetNoticeTxt;
				mConditionNoticeList.Add(conditionNotice);
			}
		}
		HomeNoticeSettings homeSettings = services.Settings;
		if (homeSettings != null)
		{
			mConditionNoticeList.Sort((IConditionNotice a, IConditionNotice b) => HomeNoticeSortHelper.Sort(homeSettings, a, b));
		}
	}

	public override void Refresh()
	{
		base.Refresh();
		UpdateMainNotice();
		mConditionNotice?.Refresh();
	}

	public override bool OnUpdate(float deltaTime)
	{
		if (mConditionNotice != null)
		{
			return mConditionNotice.OnUpdate(deltaTime);
		}
		return false;
	}

	public override string MessageTip()
	{
		return mConditionNotice?.MessageTip();
	}

	private void UpdateMainNotice()
	{
		mConditionNotice = ((mConditionNoticeList.Count > 0) ? mConditionNoticeList[0] : null);
	}
}
}
