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
using System.Linq;
using UnityEngine;
using UnityEngine.Events;

public class TaskPanel : UIBase
{
	public IHomeTaskPanelServices Services { get; set; }
	[SerializeField]
	private PanelTitle mTitle;

	[SerializeField]
	public GameObject mTabGroupGo;

	[SerializeField]
	public TabGroup mTabToggleGroup;

	[SerializeField]
	public TaskSubPanelForUsually mUsusalySubPanel;

	[SerializeField]
	public TaskSubPanelForDelegateTask mDelegateTaskSubPanel;

	[SerializeField]
	public BaseTaskSubPanel mHonorTitleSubPanel;

	[SerializeField]
	private WorldStateSwitcher<TaskType> mStateSwitcher;

	private List<TaskTab> mTaskTab = new List<TaskTab>();

	private List<TaskType> mSelectedTypes = new List<TaskType> { TaskType.All };

	public GAction OnCurrentTaskTypeChanged { get; private set; } = new GAction();

	protected void Awake()
	{
		mUsusalySubPanel.Init();
		mDelegateTaskSubPanel.Init();
		mHonorTitleSubPanel.Init();
		((UnityEvent<TabItem, bool>)mTabToggleGroup.OnTabItemChanged).AddListener((UnityAction<TabItem, bool>)MyTabToggleGroup_onToggleChanged);
		TabItem[] allTabs = mTabToggleGroup.GetAllTabs();
		for (int i = 0; i < allTabs.Length; i++)
		{
			TaskTab component = ((Component)allTabs[i]).GetComponent<TaskTab>();
			mTaskTab.Add(component);
		}
	}

	public bool ContainsCurrentTaskType(TaskType type)
	{
		if (mSelectedTypes != null)
		{
			return mSelectedTypes.Contains(type);
		}
		return false;
	}

	protected override void OnEnable()
	{
		base.OnEnable();
		int num = 0;
		TabItem tabItem = null;
		foreach (TaskTab item in mTaskTab)
		{
			bool flag = IsLimit(item.TaskTypes);
			((Component)item).gameObject.SetActive(!flag);
			if (!flag && (Object)(object)tabItem == (Object)null)
			{
				tabItem = ((Component)item).GetComponent<TabItem>();
			}
			if (!flag)
			{
				num++;
			}
		}
		if (num <= 0)
		{
			Debug.LogError(string.Concat(new object[] { "TaskPanel", " 激活的 Tab 数为 0" }));
		}
		if (num > 1)
		{
			mTabGroupGo.SetActive(true);
			mTabToggleGroup.ResetTabItem(needNotify: true, tabItem);
		}
		else
		{
			mTabGroupGo.SetActive(false);
			MyTabToggleGroup_onToggleChanged(tabItem, value: true);
		}
		Services.Player.OnTaskAdd += MainPlayer_OnTaskAdd;
		Services.Player.OnTaskUpdate += MainPlayer_OnTaskUpdate;
		Services.Player.OnTaskRemove += MainPlayer_OnTaskRemove;
	}

	private bool IsLimit(IEnumerable<TaskType> taskTypes)
	{
		foreach (TaskType taskType in taskTypes)
		{
			if (!Services.IsTaskFunctionLimited(taskType))
			{
				return false;
			}
		}
		return true;
	}

	protected override void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnTaskAdd -= MainPlayer_OnTaskAdd;
			Services.Player.OnTaskUpdate -= MainPlayer_OnTaskUpdate;
			Services.Player.OnTaskRemove -= MainPlayer_OnTaskRemove;
		}
		((MonoBehaviour)this).StopAllCoroutines();
		base.OnDisable();
	}

	private void Refresh()
	{
		TaskType[] array = mSelectedTypes.Where((TaskType it) => !Services.IsTaskFunctionLimited(it)).ToArray();
		mHonorTitleSubPanel.Setup(array);
		mDelegateTaskSubPanel.Setup(array);
		mUsusalySubPanel.Setup(array);
		if (array.Contains(TaskType.AchievementTitle))
		{
			mHonorTitleSubPanel.Show();
			mDelegateTaskSubPanel.Close();
			mUsusalySubPanel.Close();
		}
		else if (array.Contains(TaskType.Delegate))
		{
			mDelegateTaskSubPanel.Show();
			mUsusalySubPanel.Close();
			mHonorTitleSubPanel.Close();
		}
		else
		{
			mUsusalySubPanel.Show();
			mDelegateTaskSubPanel.Close();
			mHonorTitleSubPanel.Close();
		}
	}

	private void MyTabToggleGroup_onToggleChanged(TabItem obj, bool value)
	{
		if (!value)
		{
			return;
		}
		TaskTab component = ((Component)obj).GetComponent<TaskTab>();
		if ((Object)(object)component == (Object)null)
		{
			Debug.LogError(string.Concat(new object[] { "UI 制作问题！所选的标签页 ", ((Object)obj).name, " 没有配置任务类型。" }));
		}
		else
		{
			mSelectedTypes = component.TaskTypes;
			TaskType currentTab = GetCurrentTab();
			mStateSwitcher.SetState(currentTab);
			mTitle.SetKey(Services.TaskTypeTitleKey(currentTab));
			Refresh();
			OnCurrentTaskTypeChanged.Invoke();
		}
	}

	private void MainPlayer_OnTaskRemove(long taskId)
	{
		Refresh();
	}

	private void MainPlayer_OnTaskAdd(PlayerTaskDataWrap taskData)
	{
		Refresh();
	}

	private void MainPlayer_OnTaskUpdate(PlayerTaskDataWrap taskData)
	{
		if (Services.IsReceived(taskData))
		{
			Refresh();
		}
	}

	private TaskType GetCurrentTab()
	{
		List<TaskType> list = mSelectedTypes;

		if (list != null && list.Count <= 0)
		{
			Debug.LogError(string.Concat(new object[] { "TaskPanel Tab 配置错误！" }));
			return TaskType.Normal;
		}
		if (mSelectedTypes.Count == 1)
		{
			return mSelectedTypes[0];
		}
		if (mSelectedTypes.Contains(TaskType.Normal))
		{
			return TaskType.Normal;
		}
		Debug.LogError(string.Concat(new object[] { "TaskPanel 无法正确处理！" }));
		return mSelectedTypes[0];
	}

	public void SwitchToTab(TaskType type)
	{
		foreach (TaskTab item in mTaskTab)
		{
			if (item.TaskTypes.Contains(type))
			{
				mTabToggleGroup.ResetTabItem(needNotify: true, ((Component)item).GetComponent<TabItem>());
				break;
			}
		}
	}
}
}
