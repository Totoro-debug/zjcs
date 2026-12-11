// Fixed official source current source; original appearance icon state/count behavior.
using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeAwardUI;
namespace Zjcs.Official.ItemAppearanceUI
{
public class ItemIconAppendAppearance : ItemIcon, IHomeAwardAppearanceIcon
{
    private Func<DateTime> clock;
    private IAppendAppearanceItemInfo AppearanceInfo => myInfo as IAppendAppearanceItemInfo
        ?? throw new InvalidOperationException("Bind the original appearance item records.");
    public void BindClock(Func<DateTime> value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance icon.");
        clock = value ?? throw new ArgumentNullException(nameof(value));
    }
    private DateTime GetDateTime() => (clock ?? throw new InvalidOperationException("Bind the actual local clock."))();

	[SerializeField]
	private GameObject mSelectedObj;

	[SerializeField]
	private GameObject mSexLimitObj;

	private AppendAppearanceInfo mInfo;

	public override ItemIcon Init(IProfessionItemInfo info)
	{
		SetShowTimeLimit(showTimeLimit: false);
		base.Init(info);
		InitContent();
		return this;
	}

	public override ItemIcon Init(IProfessionItemData itemData)
	{
		SetShowTimeLimit(showTimeLimit: false);
		base.Init(itemData);
		InitContent();
		return this;
	}

	private void InitContent()
	{
		mInfo = AppearanceInfo.PartInfo as AppendAppearanceInfo;
		if (mInfo == null)
		{
			Debug.LogError("ItemIconAppendAppearance InitContent Failed! ItemId:" + myInfo.ClassId);
		}
		else if (AppearanceInfo.IsTimeLimit)
		{
			long count = ((myItemData != null) ? myItemData.Count : 1);
			ShowRemainTime(count);
		}
	}

	public override void Clear()
	{
		base.Clear();
		mSelectedObj.SetActive(false);
		SetSexLimitObjActive(value: false);
	}

	public override ItemIcon SetCount()
	{
		if (mInfo.ItemInfo.IsTimeLimit)
		{
			long count = ((myItemData != null) ? myItemData.Count : 1);
			ShowRemainTime(count);
			return this;
		}
		return SetCountCommon();
	}

	public override ItemIcon SetCount(long count, string countKey = "ui_ItemIcon_count_key")
	{
		if (mInfo.ItemInfo.IsTimeLimit)
		{
			ShowRemainTime(count);
			return this;
		}
		return SetCountCommon(count, countKey);
	}

	public void SetSelectedObjActive(bool value)
	{
		mSelectedObj.SetActive(value);
	}

	public void SetSexLimitObjActive(bool value)
	{
		mSexLimitObj.SetActive(value);
	}

	public bool IsSelected()
	{
		return mSelectedObj.activeSelf;
	}

	public void ShowRemainTime(TimeSpan timeSpan)
	{
		if (timeSpan.TotalDays >= 1.0)
		{
			long count = (long)Math.Ceiling(timeSpan.TotalDays);
			SetCountCommon(count, "time_day");
			return;
		}
		long num = (long)Math.Ceiling(timeSpan.TotalHours);
		if (num >= 24)
		{
			long count2 = num / 24;
			SetCountCommon(count2, "time_day");
		}
		else
		{
			SetCountCommon(num, "time_hour");
		}
	}

	public void ShowRemainTime(long count)
	{
		if (AppearanceInfo.PartInfo is AppendAppearanceInfo && AppearanceInfo.IsTimeLimit)
		{
			DateTime dateTime = GetDateTime();
			TimeSpan timeSpan = dateTime.AddHours(AppearanceInfo.ItemTimeLimitInfo.Duration * count) - dateTime;
			ShowRemainTime(timeSpan);
		}
	}
}
}
