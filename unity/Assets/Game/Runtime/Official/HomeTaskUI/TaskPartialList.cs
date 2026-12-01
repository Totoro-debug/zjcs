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
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;

public abstract class TaskPartialList<TTitle, TItem> : MonoBehaviour, LoopScrollMultiDataSource, ITaskPartialList where TTitle : Component, ITaskListTitleItem where TItem : Component, ITaskListLiteItem
{
	public IHomeTaskListServices Services { get; set; }
	[SerializeField]
	private WorldStateSwitcher<bool> mEmptyStateSwitcher;

	private List<TTitle> mTitleItems = new List<TTitle>();

	private List<TItem> mTaskItems = new List<TItem>();

	protected TaskType[] mTaskTypes;

	public LoopVerticalScrollRectMulti LoopScroll;

	protected Dictionary<int, TaskItemInfo> mRefreshInfo;

	private TaskPartialListPrefabSource mPrefabSource;

	private bool mReset = true;

	private List<PlayerTask> mCacheTasks = new List<PlayerTask>();

	private void Awake()
	{
	}

	private void OnDestroy()
	{
		LoopScroll.OnGetPrefabIdxByItemIdx -= LoopScroll_OnGetPrefabIdxByItemIdx;
	}

	public int LoopScroll_OnGetPrefabIdxByItemIdx(int itemIdx)
	{
		mRefreshInfo.TryGetValue(itemIdx, out var value);
		if (value == null)
		{
			Debug.LogError(string.Concat(new object[] { "LoopScroll_OnGetPrefabIdxByItemIdx; 数据错误 itemIdx=", itemIdx }));
			return 0;
		}
		return (int)value.TaskItemType;
	}

	public void Init()
	{
		LoopScroll.OnGetPrefabIdxByItemIdx += LoopScroll_OnGetPrefabIdxByItemIdx;
		mPrefabSource = new TaskPartialListPrefabSource();
		LoopScroll.PrefabSource = mPrefabSource;
		LoopScroll.dataSource = this;
	}

	public void ClearPoolItems()
	{
		mTitleItems.Clear();
		mTaskItems.Clear();
	}

	protected void OnDisable()
	{
		mCacheTasks.Clear();
		mReset = true;
	}

	public List<PlayerTask> CalcSources(TaskType taskType)
	{
		mCacheTasks.Clear();
		foreach (PlayerTask item in Services.Tasks)
		{
			PlayerTask value = item;
			if (CanDisplayTask(value, taskType))
			{
				mCacheTasks.Add(value);
			}
		}
		SortSources(mCacheTasks);
		return mCacheTasks;
	}

	protected virtual bool CanDisplayTask(PlayerTask task, TaskType taskType)
	{
		TaskInfo taskInfo = task.Info();
		if (Services.TaskTypeOf(task) != taskType)
		{
			return false;
		}
		if (task.Info().DisplayCondition != null && !taskInfo.DisplayCondition.IsMet(Services.Player))
		{
			return false;
		}
		return true;
	}

	protected virtual void SortSources(List<PlayerTask> sources)
	{
		sources.Sort((PlayerTask a, PlayerTask b) => Services.CompareTasks(a, b));
	}

	protected int RefreshContentForTaskTitle(int index, Dictionary<int, TaskItemInfo> funcDict, Action<TTitle> updateFunc)
	{
		TaskItemInfo taskItemInfo = new TaskItemInfo();
		taskItemInfo.TaskItemType = TaskItemType.Title;
		funcDict[index++] = taskItemInfo;
		taskItemInfo.ProvideFunc = (Transform trans, int num) =>
		{
			updateFunc(((Component)trans).GetComponent<TTitle>());
		};
		return index;
	}

	protected int RefreshContentForTaskInfo(TaskType taskType, int index, Dictionary<int, TaskItemInfo> funcDict, Action<TItem> updateFunc, Action<TItem> clearFunc)
	{
		TaskItemInfo taskItemInfo = new TaskItemInfo();
		taskItemInfo.TaskItemType = ToTaskItemType(taskType);
		funcDict[index++] = taskItemInfo;
		taskItemInfo.ReturnFunc = (Transform trans, int num) =>
		{
			TItem component = ((Component)trans).GetComponent<TItem>();
			clearFunc(component);
		};
		taskItemInfo.ProvideFunc = (Transform trans, int num) =>
		{
			updateFunc(((Component)trans).GetComponent<TItem>());
		};
		return index;
	}

	private TaskItemType ToTaskItemType(TaskType taskType)
	{
		switch (taskType)
		{
		case TaskType.Daily:
			return TaskItemType.Daily;
		case TaskType.Weekly:
			return TaskItemType.Daily;
		case TaskType.Branch:
			return TaskItemType.Branch;
		case TaskType.Delegate:
			return TaskItemType.Delegate;
		case TaskType.Normal:
		case TaskType.Profession:
		case TaskType.Main:
		case TaskType.PayActivityJump:
		case TaskType.SevenDayTask:
		case TaskType.LinkagePuzzleTask:
		case TaskType.PiggyBank:
			return TaskItemType.Normal;
		case TaskType.BattlePassDaily:
		case TaskType.BattlePassWeekly:
		case TaskType.BattlePassSeason:
		case TaskType.PayActivitySeason:
		case TaskType.PayActivityDaily:
		case TaskType.PayActivityWeekly:
		case TaskType.BingoActivityWeekly:
		case TaskType.BingoActivityDaily:
		case TaskType.BingoActivitySeason:
		case TaskType.ScratchCardActivityWeekly:
		case TaskType.ScratchCardActivityDaily:
		case TaskType.ScratchCardActivitySeason:
		case TaskType.ScratchCardActivityMain:
		case TaskType.ActivityTaskSeason:
		case TaskType.ActivityTaskDaily:
		case TaskType.ActivityTaskWeekly:
		case TaskType.PayActivityOnce:
		case TaskType.BingoActivityOnce:
		case TaskType.ActivityPayRebate:
			return TaskItemType.Daily;
		case TaskType.AchievementTitle:
			return TaskItemType.AchievementTitle;
		default:
		{
			Debug.LogWarning(string.Concat(new object[] { taskType, " 没有定义到 ", "TaskItemType", " 的转换！" }));
			return TaskItemType.Normal;
		}
		}
	}

	public void Show(TaskType[] taskTypes)
	{
		if (mTaskTypes == null || mTaskTypes.Except(taskTypes).Any())
		{
			mReset = true;
		}
		mTaskTypes = taskTypes;
		Refresh();
	}

	public void Clear()
	{
		LoopScroll.ClearCells();
		mReset = true;
	}

	protected virtual void OnRefreshEnd()
	{
	}

	protected virtual void Refresh()
	{
		float posValue = LoopScroll.verticalNormalizedPosition;
		ClearPoolItems();
		LoopScroll.ClearCells();
		(Dictionary<int, TaskItemInfo> dict, int count) loopScrollFuncInfo = GetLoopScrollFuncInfo();
		Dictionary<int, TaskItemInfo> item = loopScrollFuncInfo.dict;
		int item2 = loopScrollFuncInfo.count;
		mRefreshInfo = item;
		mPrefabSource.RefreshInfo = mRefreshInfo;
		LoopScroll.totalCount = item2;
		LoopScroll.RefillCells(0, 0f, () =>
		{
			if (mReset)
			{
				LoopScroll.verticalNormalizedPosition = 0f;
				mReset = false;
			}
			else
			{
				LoopScroll.verticalNormalizedPosition = Math.Max(0f, Math.Min(1f, posValue));
			}
		});
		mEmptyStateSwitcher.SetState(item2 <= 0);
		OnRefreshEnd();
	}

	protected virtual int CalcLoopScrollFuncInfo(TaskType taskType, int index, Dictionary<int, TaskItemInfo> dict)
	{
		List<PlayerTask> list = CalcSources(taskType);
		if (list.Count <= 0)
		{
			return index;
		}
		if (mTaskTypes.Length > 1)
		{
			index = RefreshContentForTaskTitle(index, dict, (TTitle obj) =>
			{
				obj.Show(taskType);
			});
		}
		for (int num = 0; num < list.Count; num++)
		{
			PlayerTask taskData = list[num];
			index = RefreshContentForTaskInfo(taskType, index, dict, (TItem obj) =>
			{
				obj.Show(taskData.DataWrap);
			}, (TItem obj) =>
			{
				obj.Clear();
			});
		}
		return index;
	}

	protected virtual (Dictionary<int, TaskItemInfo> dict, int count) GetLoopScrollFuncInfo()
	{
		ClearPoolItems();
		int num = 0;
		Dictionary<int, TaskItemInfo> dictionary = new Dictionary<int, TaskItemInfo>();
		for (int i = 0; i < mTaskTypes.Length; i++)
		{
			TaskType taskType = mTaskTypes[i];
			num = CalcLoopScrollFuncInfo(taskType, num, dictionary);
		}
		return (dict: dictionary, count: num);
	}

	public virtual void ProvideData(Transform transform, int index)
	{
		if (mRefreshInfo.TryGetValue(index, out var value))
		{
			value.ProvideFunc(transform, index);
		}
	}
}
}
