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

[CreateAssetMenu(fileName = "TipDotActivityEntryBinder", menuName = "ScriptableObjects/TipDotActivityEntryBinder")]
public class TipDotActivityEntryBinderSO : ScriptableObject
{
	[Serializable]
	public struct ActivityEntryNodeData
	{
		public TipDotGraphNode DefaultGraphNode;

		public MonoDictionary<int, TipDotGraphNode> OverrideGraphNodeDict;
	}

	public MonoDictionary<ActivityEntryType, ActivityEntryNodeData> BinderDict;

	public TipDotGraphNode GetNode(ActivityEntryType type, int activityId)
	{
		if (BinderDict.TryGetValue(type, out var value))
		{
			if (value.OverrideGraphNodeDict.TryGetValue(activityId, out var value2))
			{
				return value2;
			}
			return value.DefaultGraphNode;
		}
		return null;
	}
}

}
