// Fixed official task panel; state and window operations remain explicit host services.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
namespace Zjcs.Official.HomeTaskUI
{
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class TaskPartialListPrefabSource : LoopScrollMultiPrefabSource
{
	public Dictionary<int, TaskItemInfo> RefreshInfo;

	public override void ReturnObject(Transform trans, int itemIdx)
	{
		base.ReturnObject(trans, itemIdx);
		if (RefreshInfo != null && RefreshInfo.TryGetValue(itemIdx, out var value))
		{
			value.ReturnFunc?.Invoke(trans, itemIdx);
		}
	}
}
}
