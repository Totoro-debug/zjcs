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

[RequireComponent(typeof(TabItem))]
public class TaskTab : IPanelAnchor
{
	public List<TaskType> TaskTypes = new List<TaskType>();

	public override bool Parser(object obj)
	{
		if (!(obj is TaskType item))
		{
			return false;
		}
		if (!TaskTypes.Contains(item))
		{
			return false;
		}
		((Component)this).GetComponent<TabItem>().isOn = true;
		return true;
	}
}
}
