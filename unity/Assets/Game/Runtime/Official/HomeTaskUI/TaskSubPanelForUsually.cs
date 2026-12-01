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

public class TaskSubPanelForUsually : BaseTaskSubPanel
{
	private enum EmptyOrLimit
	{
		None,
		Empty,
		Limit
	}

	[SerializeField]
	private WorldStateSwitcher<TaskType> mTaskTypeLimitSwitcher;

	[SerializeField]
	private WorldStateSwitcher<EmptyOrLimit> mStateSwitcher;

	public override void Show()
	{
		TaskType selectTaskType = GetSelectTaskType();
		mTaskTypeLimitSwitcher.SetState(selectTaskType);
		EmptyOrLimit state = GetState(selectTaskType);
		mStateSwitcher.SetState(state);
		base.Show();
	}

	private TaskType GetSelectTaskType()
	{
		TaskType? taskType = null;
		TaskType[] array = mSelectedTypes;

		for (int i = 0; i < array.Length; i++)
		{
			switch (array[i])
			{
			case TaskType.Daily:
				if (taskType.HasValue)
				{
					Debug.LogError(string.Concat(new object[] { Services.GetFullName(gameObject), " 任务类型配置错误！不可同时包含 Normal, Daily, Weekly. Types: ", Services.DescribeTaskTypes(mSelectedTypes) }));
				}
				taskType = TaskType.Daily;
				break;
			case TaskType.Weekly:
				if (taskType.HasValue)
				{
					Debug.LogError(string.Concat(new object[] { Services.GetFullName(gameObject), " 任务类型配置错误！不可同时包含 Normal, Daily, Weekly. Types: ", Services.DescribeTaskTypes(mSelectedTypes) }));
				}
				taskType = TaskType.Weekly;
				break;
			case TaskType.Normal:
				if (taskType.HasValue)
				{
					Debug.LogError(string.Concat(new object[] { Services.GetFullName(gameObject), " 任务类型配置错误！不可同时包含 Normal, Daily, Weekly. Types: ", Services.DescribeTaskTypes(mSelectedTypes) }));
				}
				taskType = TaskType.Normal;
				break;
			}
		}
		if (!taskType.HasValue)
		{
			Debug.LogError(string.Concat(new object[] { Services.GetFullName(gameObject), " 任务类型配置错误！必须包含 Normal, Daily, Weekly 之一. Types: ", Services.DescribeTaskTypes(mSelectedTypes) }));
			return TaskType.Normal;
		}
		return taskType.Value;
	}

	private EmptyOrLimit GetState(TaskType taskType)
	{
		if (Services.IsTaskFunctionLimited(taskType))
		{
			return EmptyOrLimit.Limit;
		}
		int num = 0;
		TaskType[] array = mSelectedTypes;
		foreach (TaskType taskType2 in array)
		{
			num += Services.TaskCount(taskType2);
		}
		if (num <= 0)
		{
			return EmptyOrLimit.Empty;
		}
		return EmptyOrLimit.None;
	}

	private void OnEnable()
	{
		Services.Player.OnTaskAdd += MainPlayer_OnTaskAdd;
		Services.Player.OnTaskRemove += MainPlayer_OnTaskRemove;
	}

	private void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnTaskAdd -= MainPlayer_OnTaskAdd;
			Services.Player.OnTaskRemove -= MainPlayer_OnTaskRemove;
		}
	}

	private void MainPlayer_OnTaskAdd(PlayerTaskDataWrap data)
	{
		Show();
	}

	private void MainPlayer_OnTaskRemove(long id)
	{
		Show();
	}
}
}
