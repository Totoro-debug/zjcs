namespace Zjcs.Official.HomeTaskHonorUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using HonorTitleItemProvider = Zjcs.Official.TeamUI.HonorTitleItemProvider;
using AppendAppearanceInfo = HomeTaskHonorTitleInfo;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class TaskListLiteItemForHonorTitleTask : UIBase, ITaskListLiteItem
{
	public IHomeTaskHonorRowServices Services { get; set; }

	public enum Status
	{
		None,
		Processing,
		Completed,
		Received
	}

	[SerializeField]
	private Button mTipBtn;

	[SerializeField]
	private MultiLanguageText myTaskTitle;

	[SerializeField]
	private HonorTitleItemProvider mHonorTitleItemProvider;

	[SerializeField]
	private Button mDetailBtn;

	[SerializeField]
	private Button mClaimBtn;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<Status> mStatusSwitcher;

	[SerializeField]
	private MultiLanguageText mRemainTimeText;

	[SerializeField]
	private MultiLanguageText mNumberText;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<Quality> mQualitySwitcher;

	[SerializeField]
	private float mDistance;

	[SerializeField]
	private RectTransform mRectTransform;

	[SerializeField]
	private MultiLanguageText mCompleteCountText;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<bool> mCompleteCountSwitcher;

	protected Status mStatus;

	protected IHomeTaskRowInfo mTaskInfo;

	protected ICondition.DataHub mDataHub = new ICondition.DataHub();

	private long mTaskId;

	private bool mIsLeft;

	public PlayerTask MyData => Services.Player?.GetTaskData(mTaskId);

	public bool IsFinish => Services.IsFinished(MyData);

	public bool IsCompletedState => MyData.IsCompletedState();

	public bool IsProcessing => Services.IsProcessing(MyData);

	protected override void Start()
	{
		base.Start();
		if ((Object)(object)mTipBtn != (Object)null)
		{
			((UnityEvent)mTipBtn.onClick).AddListener((UnityAction)OnTipBtnClick);
		}
		if ((Object)(object)mDetailBtn != (Object)null)
		{
			((UnityEvent)mDetailBtn.onClick).AddListener((UnityAction)OnDetailBtnClick);
		}
		if ((Object)(object)mClaimBtn != (Object)null)
		{
			((UnityEvent)mClaimBtn.onClick).AddListener((UnityAction)OnCanReceiveBtnClick);
		}
	}

	protected override void OnEnable()
	{
		base.OnEnable();
		Services.Player.OnTaskUpdate += MainPlayer_OnTaskUpdate;
		Services.OnFinishedTaskAdded += MainPlayer_OnAddFinishedTask;
		Services.OnHonorTitleCompleteCountUpdate += new Action(MainPlayer_OnAchievementTitleCompleteCountDataUpdate);
		((Component)mTipBtn).gameObject.SetActive(false);
	}

	protected override void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnTaskUpdate -= MainPlayer_OnTaskUpdate;
			Services.OnFinishedTaskAdded -= MainPlayer_OnAddFinishedTask;
			Services.OnHonorTitleCompleteCountUpdate -= new Action(MainPlayer_OnAchievementTitleCompleteCountDataUpdate);
		}
		base.OnDisable();
	}

	private void MainPlayer_OnAddFinishedTask(int taskClassId)
	{
		if (mTaskInfo.ClassId == taskClassId)
		{
			Refresh();
		}
	}

	private void MainPlayer_OnAchievementTitleCompleteCountDataUpdate()
	{
		RefreshCompleteCountText();
	}

	protected virtual void MainPlayer_OnTaskUpdate(PlayerTaskDataWrap taskData)
	{
		if (taskData.TaskId == mTaskId)
		{
			Refresh();
		}
	}

	public void SetIsLeft(bool isLeft)
	{
		mIsLeft = isLeft;
	}

	public virtual void Show(PlayerTaskDataWrap task)
	{
		mTaskId = task.TaskId;
		mTaskInfo = Services.Info(task);
		if ((Object)(object)myTaskTitle != (Object)null)
		{
			myTaskTitle.SetKey(Services.GetTaskTitleKey(mTaskInfo.ClassId));
		}
		Refresh();
	}

	protected virtual void Refresh()
	{
		if (MyData != null)
		{
			if (mIsLeft)
			{
				SetAnchorLeft();
			}
			else
			{
				SetAnchorRight();
			}
			mDataHub.Supply(ConditionDataType.Player, Services.Player);
			mDataHub.Supply(ConditionDataType.TaskData, MyData.DataWrap);
			RefreshStatus();
			RefreshRemainTime();
			RefreshHonorTitle();
			RefreshNumberText();
			RefreshCompleteCountText();
		}
	}

	private void SetAnchorLeft()
	{
		mRectTransform.anchorMin = new Vector2(0f, mRectTransform.anchorMin.y);
		mRectTransform.anchorMax = new Vector2(0f, mRectTransform.anchorMax.y);
		mRectTransform.pivot = new Vector2(0f, mRectTransform.pivot.y);
		mRectTransform.anchoredPosition = new Vector2(0f - mDistance, mRectTransform.anchoredPosition.y);
	}

	private void SetAnchorRight()
	{
		mRectTransform.anchorMin = new Vector2(1f, mRectTransform.anchorMin.y);
		mRectTransform.anchorMax = new Vector2(1f, mRectTransform.anchorMax.y);
		mRectTransform.pivot = new Vector2(1f, mRectTransform.pivot.y);
		mRectTransform.anchoredPosition = new Vector2(mDistance, mRectTransform.anchoredPosition.y);
	}

	protected (long current, long target) GetProgressValue()
	{
		if (MyData != null && !MyData.IsCompletedState())
		{
			return Services.Progress(MyData);
		}
		return (current: 1L, target: 1L);
	}

	private Status GetCurrentStatus()
	{
		if (MyData == null)
		{
			return Status.None;
		}
		if (IsFinish)
		{
			return Status.Received;
		}
		if (IsCompletedState)
		{
			return Status.Completed;
		}
		if (IsProcessing)
		{
			return Status.Processing;
		}
		return Status.None;
	}

	protected void RefreshStatus()
	{
		mStatus = GetCurrentStatus();
		mStatusSwitcher.SetState(mStatus);
	}

	private void RefreshRemainTime()
	{
		AppendAppearanceInfo honorTitleInfo = GetHonorTitleInfo();
		if (honorTitleInfo != null)
		{
			int num = honorTitleInfo.DurationHours / 24;
			mRemainTimeText.Format(CultureNumberArg.Compact(num));
		}
	}

	private AppendAppearanceInfo GetHonorTitleInfo()
	{
		Dictionary<int, long> reward = Services.Reward(MyData);
		if (reward == null || reward.Count != 1)
		{
			return null;
		}
		int key = reward.Keys.ToList()[0];
		if (!Services.TryGetHonorTitle(key, out var config))
		{
			return null;
		}
		return config;
	}

	private void RefreshHonorTitle()
	{
		AppendAppearanceInfo honorTitleInfo = GetHonorTitleInfo();
		if (honorTitleInfo != null)
		{
			mHonorTitleItemProvider.Init(honorTitleInfo.ClassId);
			mQualitySwitcher.SetState(Services.HonorTitleQuality(honorTitleInfo.ClassId));
			((Component)mTipBtn).gameObject.SetActive(CanTipBtn(honorTitleInfo.ClassId));
		}
	}

	private bool CanTipBtn(int classId)
	{
		if (Services.HasHonorTitleTip(classId))
		{
			return true;
		}
		return false;
	}

	private void RefreshNumberText()
	{
		var (value, value2) = Services.Progress(MyData);
		mNumberText.Format(CultureNumberArg.Compact(value), CultureNumberArg.Compact(value2));
	}

	private void RefreshCompleteCountText()
	{
		mCompleteCountSwitcher.SetState(state: false);
		AppendAppearanceInfo honorTitleInfo = GetHonorTitleInfo();
		if (honorTitleInfo != null)
		{
			int num = 0;
			num = ((!Services.TryGetHonorTitleCompleteCount(honorTitleInfo.ClassId, out var value)) ? (Services.HasExpiredHonorTitle(honorTitleInfo.ClassId) ? 1 : 0) : value);
			if (num > 0)
			{
				mCompleteCountSwitcher.SetState(state: true);
			}
		}
	}

	public virtual void Clear()
	{
	}

	private void OnTipBtnClick()
    {
        var info = GetHonorTitleInfo();
        if (info != null && Services.TryGetHonorTitleTip(info.ClassId, out var value) && value.Count == 2)
            Services.OpenHonorEntryDetail(value[0], value[1], false);
    }

	private void OnDetailBtnClick()
	{
		OnDetailBtnClickImpl();
	}

	protected void OnDetailBtnClickImpl()
	{
		if (CanBeClick())
		{
			OnCanReceiveBtnClickImpl();
			return;
		}
		AppendAppearanceInfo info = GetHonorTitleInfo();
		if (info != null)
		{
			Services.OpenHonorTitleDetail(info.ClassId, 0L);
		}
	}

	private void OnCanReceiveBtnClick()
	{
		if (CanBeClick())
		{
			OnCanReceiveBtnClickImpl();
		}
	}

	protected void OnCanReceiveBtnClickImpl()
	{
		Services.OpenHonorTitleClaim(MyData);
	}

	private bool CanBeClick()
	{
		if (MyData == null)
		{
			return false;
		}
		if (Services.TryPreviewLimit(MyData, out var isLimited))
		{
			return !isLimited;
		}
		if (mStatus != Status.Completed)
		{
			return false;
		}
		return true;
	}
}

}
