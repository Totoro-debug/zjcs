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
using UnityEngine;
using UnityEngine.UI;

public class TaskListTitleItem : UIBase, ITaskListTitleItem
{
	public Image Icon;

	public MultiLanguageText TitleText;

	public MonoDictionary<TaskType, Color> ColorDict;

	[SerializeField]
	private Color mDefaultColor;

	public void Show(TaskType taskType)
	{
		TitleText.SetKey((typeof(TaskType).Name + "." + taskType));
		if (ColorDict.TryGetValue(taskType, out var value))
		{
			((Graphic)Icon).color = value;
		}
		else
		{
			((Graphic)Icon).color = mDefaultColor;
		}
	}
}
}
