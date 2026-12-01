namespace Zjcs.Official.HomeTaskActivityUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using System;
using System.Collections.Generic;
using UnityEngine;

public class PiggyBankTaskActivitySlot : MonoBehaviour
{
	public IHomeTaskActivityServices Services { get; set; }

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<bool> mIsActivityOpen;

	[SerializeField]
	private TaskPanel mTaskPanel;

	[SerializeField]
	private List<TaskType> mShowTaskTypes = new List<TaskType>
	{
		TaskType.Daily,
		TaskType.Weekly
	};

	private const int kActivityType = 55;

	private IDisposable mTabSubscribeDisposable;

	private void OnEnable()
	{
		Services.OnActivitiesUpdate += new Action<int>(OnActivitiesUpdate);
		Services.OnActivityOpen += new Action<HomeTaskActivityData>(OnActivityOpen);
		Services.OnActivityClose += new Action<HomeTaskActivityData>(OnActivityClose);
		mTabSubscribeDisposable = default;
		mTabSubscribeDisposable = mTaskPanel.OnCurrentTaskTypeChanged.Subscribe(Refresh);
		Refresh();
	}

	private void OnDisable()
	{
		if (Services != null)
		{
			Services.OnActivitiesUpdate -= new Action<int>(OnActivitiesUpdate);
			Services.OnActivityOpen -= new Action<HomeTaskActivityData>(OnActivityOpen);
			Services.OnActivityClose -= new Action<HomeTaskActivityData>(OnActivityClose);
		}
		mTabSubscribeDisposable.Dispose();
	}

	private void OnActivitiesUpdate(int type)
	{
		if (type == 55)
		{
			Refresh();
		}
	}

	private void OnActivityOpen(HomeTaskActivityData data)
	{
		if (data.ActivityType == 55)
		{
			Refresh();
		}
	}

	private void OnActivityClose(HomeTaskActivityData data)
	{
		if (data.ActivityType == 55)
		{
			Refresh();
		}
	}

	private void Refresh()
	{
		bool state = Services.HasActivity(55) && IsShowTaskTypeMatched();
		mIsActivityOpen.SetState(state);
	}

	private bool IsShowTaskTypeMatched()
	{
		if (mShowTaskTypes == null)
		{
			return false;
		}
		foreach (TaskType mShowTaskType in mShowTaskTypes)
		{
			if (mTaskPanel.ContainsCurrentTaskType(mShowTaskType))
			{
				return true;
			}
		}
		return false;
	}
}

}
