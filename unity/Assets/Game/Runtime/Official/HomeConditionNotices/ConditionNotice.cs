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
public class ConditionNotice<T> : IConditionNotice where T : IHomeNoticeCondition
{
	protected readonly IHomeNoticeServices Services;

	public T Condition { get; }

	public ConditionType ConditionType => Condition.Type;

	public Action<string, object[]> OnNoticeTxtUpdate { get; set; }

	public ConditionNotice(IHomeNoticeServices services, IHomeNoticeCondition condition)
	{
		Services = services ?? throw new ArgumentNullException(nameof(services));
		Condition = (T)condition;
	}

	protected virtual void UpdateText()
	{
		(long, long) progress = Condition.GetProgress();
		SetNoticeTxt($"home_notice_{Condition.Type}_ui", progress.Item2);
	}

	protected void SetNoticeTxt(string key, params object[] args)
	{
		try
		{
			OnNoticeTxtUpdate?.Invoke(key, args);
		}
		catch (Exception exception)
		{
			Services.ReportFailure(exception);
		}
	}

	public virtual string MessageTip()
	{
		(long, long) progress = Condition.GetProgress();
		return Services.Format($"home_notice_{Condition.Type}_tip", progress.Item2);
	}

	public virtual void Refresh()
	{
		UpdateText();
	}

	public virtual bool OnUpdate(float deltaTime)
	{
		return false;
	}

	public bool IsMet()
	{
		return Condition.IsMet();
	}
}
}
