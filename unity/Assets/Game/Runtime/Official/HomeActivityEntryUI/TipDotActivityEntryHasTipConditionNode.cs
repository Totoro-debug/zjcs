// Original activity-entry tip node; explicit local event/profile ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.ActivityBattleUI;
using TipDotDynamicLinkNodeBase = Zjcs.Official.HomeTipDots.TipDotDynamicLinkNodeBase;
using ActivityCategoryType = Zjcs.Official.HomeFunctionMenuUI.HomeMenuConfigurationRules.ActivityCategoryType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using Object = UnityEngine.Object;

namespace Zjcs.Official.HomeActivityEntryUI
{
[Serializable]
public class TipDotActivityEntryHasTipConditionNode : TipDotConditionNodeBase
{
	public RedDotType mRedDotType;

	public ActivityCategoryType CategoryType;

	public IHomeActivityEntryTipServices Services { get; set; }

	private Action mOnShowUpdate;

	public override void Init()
	{
		base.Init();
		mOnShowUpdate = OnShowUpdate;
		Services.ActivitiesUpdated += OnActivitiesUpdate;
		Services.ActivityRemoved += OnActivitiesRemove;
		AddListenerActivityEntryRedDotAgent();
	}

	public override void Release()
	{
		Services.ActivitiesUpdated -= OnActivitiesUpdate;
		Services.ActivityRemoved -= OnActivitiesRemove;
		RemoveListenerActivityEntryRedDotAgent();
		mOnShowUpdate = null;
		base.Release();
	}

	private void AddListenerActivityEntryRedDotAgent()
	{
		foreach (IHomeActivityEntryData activityEntryData in Services.ActivityEntryDatas)
		{
			if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType && activityEntryData.ActivityEntryRedDotAgents != null && activityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value) && value != null)
			{
				value.OnShowUpdate += mOnShowUpdate;
			}
		}
	}

	private void RemoveListenerActivityEntryRedDotAgent()
	{
		foreach (IHomeActivityEntryData activityEntryData in Services.ActivityEntryDatas)
		{
			if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType && activityEntryData.ActivityEntryRedDotAgents != null && activityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value) && value != null)
			{
				value.OnShowUpdate -= mOnShowUpdate;
			}
		}
	}

	private void OnShowUpdate()
	{
		SetDirty();
	}

	private void OnActivitiesRemove(IHomeActivityEntryData activityEntryData)
	{
		if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType && activityEntryData.ActivityEntryRedDotAgents != null && activityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value) && value != null)
		{
			value.OnShowUpdate -= mOnShowUpdate;
		}
	}

	private void OnActivitiesUpdate()
	{
		RemoveListenerActivityEntryRedDotAgent();
		AddListenerActivityEntryRedDotAgent();
		SetDirty();
	}

	public override bool CheckShowTip()
	{
		foreach (IHomeActivityEntryData activityEntryData in Services.ActivityEntryDatas)
		{
			if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType && activityEntryData.ActivityEntryRedDotAgents != null && activityEntryData.ActivityEntryRedDotAgents.TryGetValue(mRedDotType, out var value) && value != null && value.IsShow())
			{
				return true;
			}
		}
		return false;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotActivityEntryHasTipConditionNode tipDotActivityEntryHasTipConditionNode = new TipDotActivityEntryHasTipConditionNode();
		tipDotActivityEntryHasTipConditionNode.Fill(this);
		return tipDotActivityEntryHasTipConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotActivityEntryHasTipConditionNode tipDotActivityEntryHasTipConditionNode = source as TipDotActivityEntryHasTipConditionNode;
		if (tipDotActivityEntryHasTipConditionNode == null)
		{
			throw new ArgumentException("Use the original activity-entry node type.", nameof(source));
		}
		Fill(tipDotActivityEntryHasTipConditionNode);
	}

	public void Fill(TipDotActivityEntryHasTipConditionNode obj)
	{
		mRedDotType = obj.mRedDotType;
		CategoryType = obj.CategoryType;
	}
}
}
