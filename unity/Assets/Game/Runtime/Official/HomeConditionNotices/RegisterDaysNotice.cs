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
public class RegisterDaysNotice : ConditionNotice<IHomeNoticeCondition>
{
	private long mRemainSeconds;

	private float mTimer;

	public override void Refresh()
	{
		DateTime createTime = Services.CreateTime;
		double num = (new DateTime(createTime.Year, createTime.Month, createTime.Day).AddDays(Condition.Day) - Services.GetDateTime()).TotalSeconds + 1.0;
		mRemainSeconds = ((num <= 0.0) ? 0 : ((long)num));
		long num2 = 60L;
		mTimer = num2 - mRemainSeconds % num2;
		base.Refresh();
	}

	public override bool OnUpdate(float deltaTime)
	{
		mTimer += deltaTime;
		if ((double)mTimer >= 60.0)
		{
			mTimer = 0f;
			mRemainSeconds -= 60L;
			UpdateText();
		}
		if (mRemainSeconds <= 0)
		{
			mRemainSeconds = 0L;
			return true;
		}
		return base.OnUpdate(deltaTime);
	}

	protected override void UpdateText()
	{
		if ((double)mRemainSeconds < 3600.0)
		{
			SetNoticeTxt("home_notice_minute_ui", CalcRemainMinute(mRemainSeconds));
		}
		else if ((double)mRemainSeconds < 86400.0)
		{
			SetNoticeTxt("home_notice_hour_ui", (int)((double)mRemainSeconds / 3600.0));
		}
		else
		{
			SetNoticeTxt("home_notice_day_ui", (int)((double)mRemainSeconds / 86400.0));
		}
	}

	public override string MessageTip()
	{
		if ((double)mRemainSeconds < 3600.0)
		{
			return Services.Format("home_notice_minute_tip", CalcRemainMinute(mRemainSeconds));
		}
		if ((double)mRemainSeconds < 86400.0)
		{
			return Services.Format("home_notice_hour_tip", (int)((double)mRemainSeconds / 3600.0));
		}
		return Services.Format("home_notice_day_tip", (int)((double)mRemainSeconds / 86400.0));
	}

	private long CalcRemainMinute(long remainSeconds)
	{
		if ((double)remainSeconds < 60.0)
		{
			return 1L;
		}
		return (long)((double)remainSeconds / 60.0);
	}

	public RegisterDaysNotice(IHomeNoticeServices services, IHomeNoticeCondition condition)
		: base(services, condition)
	{
	}
}
}
