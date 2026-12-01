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
using Zjcs.Official.ActivityBattleUI;
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public abstract class BaseTaskListLiteItem : UIBase, ITaskListLiteItem
{
	public IHomeTaskRowServices Services { get; set; }
	public enum Status
	{
		None,
		Claim,
		Jump,
		HandIn,
		Finished,
		Abandoned,
		FunctionLimit
	}

	[SerializeField]
	private MultiLanguageText myTaskTitle;

	[SerializeField]
	private Toggle myPinnedToggle;

	[SerializeField]
	private Transform myAwardSlot;

	[SerializeField]
	private Button mDetailBtn;

	[SerializeField]
	private Button mClaimBtn;

	[SerializeField]
	private Button mJumpBtn;

	[SerializeField]
	private Button mHandInBtn;

	[SerializeField]
	private MultiLanguageText mJumpText;

	[SerializeField]
	private MultiLanguageText mConditionLimitDesc;

	[SerializeField]
	private GameObject mConditionLimitGo;

	[SerializeField]
	private CountdownText mCountdown;

	[SerializeField]
	private WorldStateSwitcher<Status> mStateSwitcher;

	protected Status mStatus;

	private List<ItemIcon> myItemIcons = new List<ItemIcon>();

	protected IHomeTaskRowInfo mTaskInfo;

	protected ICondition.DataHub mDataHub = new ICondition.DataHub();

	private IDisposable mConditionRegistration;

	private long mTaskId;

	private IMapInputSupportHandlerProxy mMapInput => Services.mMapInput;

	private INavigateManager NavigateManager => Services.NavigateManager;

	private IItemIconManager ItemIconManager => Services.ItemIconManager;

	public bool IsFinish => Services.IsFinished(MyData);

	public PlayerTask MyData => Services.Player?.GetTaskData(mTaskId);

	protected override void Start()
	{
		base.Start();
		if ((UnityEngine.Object)(object)mDetailBtn != (UnityEngine.Object)null)
		{
			((UnityEvent)mDetailBtn.onClick).AddListener((UnityAction)OnDetailBtnClick);
		}
		if ((UnityEngine.Object)(object)mClaimBtn != (UnityEngine.Object)null)
		{
			((UnityEvent)mClaimBtn.onClick).AddListener((UnityAction)OnSubmiBtnClick);
		}
		if ((UnityEngine.Object)(object)mJumpBtn != (UnityEngine.Object)null)
		{
			((UnityEvent)mJumpBtn.onClick).AddListener((UnityAction)OnJumpBtnClick);
		}
		if ((UnityEngine.Object)(object)mHandInBtn != (UnityEngine.Object)null)
		{
			((UnityEvent)mHandInBtn.onClick).AddListener((UnityAction)OnClickHandInBtn);
		}
		if ((UnityEngine.Object)(object)myPinnedToggle != (UnityEngine.Object)null)
		{
			((UnityEvent<bool>)(object)myPinnedToggle.onValueChanged).AddListener((UnityAction<bool>)OnPinClick);
		}
	}

	protected override void OnEnable()
	{
		base.OnEnable();
		Services.Player.OnTaskUpdate += MainPlayer_OnTaskUpdate;
		Services.OnFinishedTaskAdded += MainPlayer_OnAddFinishedTask;
	}

	protected override void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnTaskUpdate -= MainPlayer_OnTaskUpdate;
			Services.OnFinishedTaskAdded -= MainPlayer_OnAddFinishedTask;
		}
		RecycleItemIcons();
		base.OnDisable();
	}

	private void MainPlayer_OnAddFinishedTask(int taskClassId)
	{
		if (mTaskInfo.ClassId == taskClassId)
		{
			Refresh();
		}
	}

	protected virtual void MainPlayer_OnTaskUpdate(PlayerTaskDataWrap taskData)
	{
		if (taskData.TaskId == mTaskId)
		{
			Refresh();
		}
	}

	protected virtual void OnConditionUpdate()
	{
	}

	public virtual void Show(PlayerTaskDataWrap task)
	{
		InitWrapper(() =>
		{
			mTaskId = task.TaskId;
			mTaskInfo = Services.Info(task);
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		if ((UnityEngine.Object)(object)myTaskTitle != (UnityEngine.Object)null)
		{
			myTaskTitle.SetKey(Services.GetTaskTitleKey(mTaskInfo.ClassId));
		}
		mConditionRegistration = Services.SubscribeCondition(mTaskInfo.FinishCondition, OnConditionUpdate);
		if (MyData != null)
		{
			Refresh();
		}
	}

	protected override void OnDisableAndInited()
	{
		mConditionRegistration?.Dispose();
		mConditionRegistration = null;
		base.OnDisableAndInited();
	}

	protected virtual void Refresh()
	{
		if (MyData != null)
		{
			mDataHub.Supply(ConditionDataType.Player, Services.Player);
			mDataHub.Supply(ConditionDataType.TaskData, MyData.DataWrap);
			RefreshStatus();
			RefreshPinState();
			RefreshAward();
			TryShowCountdown();
		}
	}

	private void RefreshPinState()
	{
		if (!((UnityEngine.Object)(object)myPinnedToggle == (UnityEngine.Object)null))
		{
			((Component)myPinnedToggle).gameObject.SetActive(Services.CanBePinned(mTaskInfo.TaskType));
			myPinnedToggle.isOn = Services.Player.IsPinnedTask(MyData.TaskId);
		}
	}

	protected abstract void RefreshAward();

	protected void RefreshAwardCommon(int ignoreAwardId = -1)
	{
		RecycleItemIcons();
		myAwardSlot.DestroyActivedChildren();
		Services.PopulateRewardIcons(MyData, myAwardSlot, myItemIcons, ignoreAwardId);
	}

	private void RecycleItemIcons()
	{
		foreach (ItemIcon myItemIcon in myItemIcons)
		{
			ItemIconManager.RecycleIcon(myItemIcon);
		}
		myItemIcons.Clear();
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
			return Status.Finished;
		}
		if (!Services.CanContinue(MyData))
		{
			return Status.Abandoned;
		}
		if (MyData.CanGetReward(Services.Player))
		{
			return Status.Claim;
		}
		if (CheckShowJumpBtn() && MyData.CanNavigate())
		{
			ICondition finishCondition = MyData.Info().FinishCondition;
			if (Services.CanHandIn(MyData) || finishCondition.IsMet(mDataHub))
			{
				return Status.HandIn;
			}
			return Status.Jump;
		}
		return Status.None;
	}

	protected void RefreshStatus()
	{
		mStatus = GetCurrentStatus();
		mStateSwitcher.SetState(mStatus);
		if (mStatus == Status.Jump)
		{
			string key = "condition_Common_jump";
			if (Services.TryJumpKey(MyData, out string originalJumpKey))
			{
				key = originalJumpKey;
			}
			mJumpText.SetKey(key);
		}
		bool active = false;
		Services.TryPreviewLimit(MyData, out var isLimited);
		if (isLimited)
		{
			active = true;
			if ((UnityEngine.Object)(object)mConditionLimitDesc != (UnityEngine.Object)null)
			{
				mConditionLimitDesc.SetKey(Services.PreviewLimitDescription(MyData));
			}
		}
		if ((UnityEngine.Object)(object)mConditionLimitGo != (UnityEngine.Object)null)
		{
			mConditionLimitGo.SetActive(active);
		}
	}

	protected virtual bool CheckShowJumpBtn()
	{
		return true;
	}

	public virtual void Clear()
	{
	}

	private void OnDetailBtnClick()
	{
		if (CanBeClick())
		{
			OnDetailBtnClickImpl();
		}
	}

	protected abstract void OnDetailBtnClickImpl();

	private void OnSubmiBtnClick()
	{
		if (CanBeClick())
		{
			OnSubmiBtnClickImpl();
		}
	}

	protected abstract void OnSubmiBtnClickImpl();

	protected virtual void OnJumpBtnClick()
    {
        if (CanBeClick()) Services.Navigate(MyData, OnNavigateResultHandle);
    }

	private void OnNavigateResultHandle(int retCode)
    {
        if (retCode == 11 || retCode == 311) Services.CloseParent(gameObject);
    }

	private void OnPinClick(bool isOn)
    {
        if (!CanBeClick() || MyData == null || MyData.DataWrap.Pinned == isOn) return;
        if (!isOn)
            Services.CancelPinTasks(new List<long> { MyData.TaskId }, false,
                () => Services.SystemMessage("task_cancel_pin_tip"));
        else
            Services.PinTask(MyData.TaskId, true, () => Services.SystemMessage("task_pin_tip"));
    }

	protected void OnClickHandInBtn()
    {
        if (!CanBeClick()) return;
        var info = Services.Info(MyData);
        if (!Services.IsHandInCondition(info.FinishCondition)) return;
        if (info.IsUnlimit || info.CompletedTimes > 1) Services.OpenHandInDialog(MyData);
        else Services.HandIn(MyData);
    }

	private void TryShowCountdown()
	{
		if (!((UnityEngine.Object)(object)mCountdown == (UnityEngine.Object)null))
		{
			if (MyData.ShouldShowCountdown())
			{
				TimeSpan? remainTime = MyData.GetRemainTime();
				mCountdown.Show(remainTime.Value, OnTimeout);
			}
			else
			{
				mCountdown.Hide();
			}
		}
	}

	private void OnTimeout()
    {
        Services.RefreshLimitTimeTask(mTaskId, false);
        mCountdown.Hide();
    }

	private bool CanBeClick()
	{
		if (MyData == null)
		{
			return false;
		}
		Services.TryPreviewLimit(MyData, out var isLimited);
		return !isLimited;
	}
}
}
