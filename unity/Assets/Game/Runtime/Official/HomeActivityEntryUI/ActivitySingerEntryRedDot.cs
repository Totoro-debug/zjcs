// Verified original controller; explicit dependency and serialization ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ActivityBattleUI;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ShowRemainTimeInfo = Zjcs.Official.WorldUI.WorldShowRemainTimeInfo;
using ETimeSpanFormatType = Zjcs.Official.WorldUI.WorldTimeSpanFormatType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using NavigateResult = Zjcs.Official.HomeActivityEntryUI.HomeActivityNavigateResult;
using StateSwitcherBool = Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;

namespace Zjcs.Official.HomeActivityEntryUI
{

public class ActivitySingerEntryRedDot : RedDotItemBase
{
	[SerializeField]
	private RedDotType mRedDotType;

	private Action mOnShowUpdate;

	private IHomeActivityEntryData mActivityEntryData;

	private bool mIsAddListener;

	private void Awake()
	{
		mOnShowUpdate = OnShowUpdate;
	}

	public void SetActivityEntryData(IHomeActivityEntryData activityEntryData)
	{
		if (mActivityEntryData != null)
		{
			RemoveListenerActivityEntryRedDotAgent();
		}
		mActivityEntryData = activityEntryData;
		AddListenerActivityEntryRedDotAgent();
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		AddListenerActivityEntryRedDotAgent();
	}

	protected override void OnDisableAndInited()
	{
		RemoveListenerActivityEntryRedDotAgent();
		base.OnDisableAndInited();
	}

	public override bool ShowRedDot()
	{
		if (!base.ShowRedDot())
		{
			return SubShowRedDot();
		}
		return true;
	}

	private bool SubShowRedDot()
	{
		if (mActivityEntryData == null)
		{
			return false;
		}
		if (mActivityEntryData.ActivityEntryRedDotAgents == null || !mActivityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value))
		{
			return false;
		}
		return value?.IsShow() ?? false;
	}

	private void AddListenerActivityEntryRedDotAgent()
	{
		if (!mIsAddListener && mActivityEntryData != null && mActivityEntryData.ActivityEntryRedDotAgents != null && mActivityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value) && value != null)
		{
			value.OnShowUpdate += mOnShowUpdate;
			mIsAddListener = true;
		}
	}

	private void RemoveListenerActivityEntryRedDotAgent()
	{
		if (mIsAddListener && mActivityEntryData != null && mActivityEntryData.ActivityEntryRedDotAgents != null && mActivityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value) && value != null)
		{
			value.OnShowUpdate -= mOnShowUpdate;
			mIsAddListener = false;
		}
	}

	private void OnShowUpdate()
	{
		SetDirty();
	}
}

}
