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
using Zjcs.Official.PartnersUI;
using System.Collections.Generic;
using System.Linq;

public class TaskPartialListForDelegateTask : TaskPartialList<TaskListTitleItem, TaskListLiteItemForDelegateTask>
{
    private IHomeDelegateTaskListServices DelegateServices => (IHomeDelegateTaskListServices)Services;
	public ListItemShowSequence ShowSequence;

	private bool mIsEnterFirstShow;

	private void OnEnable()
	{
		mIsEnterFirstShow = true;
	}

	protected override int CalcLoopScrollFuncInfo(TaskType taskType, int index, Dictionary<int, TaskItemInfo> dict)
	{
		List<PlayerTask> source = CalcSources(taskType);
		source = source.Where((PlayerTask task) => !DelegateServices.IsReceived(task)).ToList();
		int count = source.Count;
		if (count <= 0)
		{
			return index;
		}
		for (int num = 0; num < count; num++)
		{
			PlayerTask taskData = source[num];
			index = RefreshContentForTaskInfo(TaskType.Delegate, index, dict, (TaskListLiteItemForDelegateTask obj) =>
			{
				if (mIsEnterFirstShow)
				{
					obj.SetListItemShowSequence(ShowSequence);
				}
				obj.Show(taskData.DataWrap);
			}, (TaskListLiteItemForDelegateTask obj) =>
			{
				obj.ClearListItemShowSequence();
				obj.Clear();
			});
		}
		return index;
	}

	protected override void OnRefreshEnd()
	{
		base.OnRefreshEnd();
		mIsEnterFirstShow = false;
	}

	protected override void SortSources(List<PlayerTask> sources)
	{
		sources.Sort((PlayerTask a, PlayerTask b) => DelegateServices.CompareDelegateTasks(a, b));
	}
}
}
