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
public class TaskListLiteItemForUsually : BaseTaskListLiteItem
{
	protected override void OnDetailBtnClickImpl()
	{
		Services.OpenTaskDetail(MyData);
	}

	protected override void OnSubmiBtnClickImpl()
	{
		MyData.Submit(Services.Player, 1L);
	}

	protected override void RefreshAward()
	{
		RefreshAwardCommon();
	}
}
}
