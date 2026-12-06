using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.HomeCountControlsUI;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
public class AutoInteractionDialog : UIBase
{
	[SerializeField]
	private int mMaxNotCostTouchTimes = 100;

	[SerializeField]
	private SetCountSlider mTouchTimesSlider;

	[SerializeField]
	private TMP_InputField mTouchTimesInputField;

	[SerializeField]
	private WorldStateSwitcher<bool> mIsCanSetTouchTimesStateSwitch;

	[SerializeField]
	private WorldStateSwitcher<bool> mIsStartAutoInteractionStateSwitch;

	[SerializeField]
	private Button mStopAutoInteractionBtn;

	[SerializeField]
	private Button mStartAutoInteractionBtn;

	[SerializeField]
	private WorldItemProgress mTiliProgess;

	private IAutoInteractionSupporter mAutoInteractionSupporter;

	private Action mRefreshCallback;

	private long mSelectedTouchTimes = 1L;

	private int mAppliedMaxTouchTimes = -1;

	private TrackingDisposableBag mEventDisposable;
	public IMapAutoInteractionHandler MapAutoInteractionHandler { get; set; }
	

	public IMapAutoInteractionUiServices Services { get; set; }
	private void Awake()
	{
		((UnityEvent)mStartAutoInteractionBtn.onClick).AddListener((UnityAction)OnClickStartAutoInteractionBtn);
		((UnityEvent)mStopAutoInteractionBtn.onClick).AddListener((UnityAction)OnClickStopAutoInteractionBtn);
		mTouchTimesSlider.OnCurrentCountUpdate += OnTouchTimesSliderChanged;
	}

	protected override void OnDestroy()
	{
		((UnityEvent)mStartAutoInteractionBtn.onClick).RemoveListener((UnityAction)OnClickStartAutoInteractionBtn);
		((UnityEvent)mStopAutoInteractionBtn.onClick).RemoveListener((UnityAction)OnClickStopAutoInteractionBtn);
		mTouchTimesSlider.OnCurrentCountUpdate -= OnTouchTimesSliderChanged;
		base.OnDestroy();
	}

	public void Init(IAutoInteractionSupporter autoInteractionSupporter, Action refreshCallback = null)
	{
		InitWrapper(() =>
		{
			mAutoInteractionSupporter = autoInteractionSupporter;
			mRefreshCallback = refreshCallback;
			mSelectedTouchTimes = ((!autoInteractionSupporter.IsHostingByTimes) ? 1 : autoInteractionSupporter.HostingTouchTimes);
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mAppliedMaxTouchTimes = -1;
		mEventDisposable = default;
		mEventDisposable.Add(Services.SubscribeAutoState(Instance_OnAutoInteractionStatesUpdated));
		mAutoInteractionSupporter.OnProgressUpdated += OnProgressUpdated;
		Services.Player.OnItemCountUpdate += OnItemCountUpdate;
		Services.Player.OnItemLocked += new Action<ulong, int>(OnItemLocked);
		Services.Player.OnItemUnlocked += new Action<ulong, int>(OnItemUnlocked);
		Refresh();
	}

	private void OnItemCountUpdate(TrackingPlayerItem itemDataWrap, long preCount, object awardSourceData)
	{
		OnItemUpdate(itemDataWrap.Id);
	}

	private void OnItemLocked(ulong itemIndex, int itemId)
	{
		OnItemUpdate(itemId);
	}

	private void OnItemUnlocked(ulong itemIndex, int itemId)
	{
		OnItemUpdate(itemId);
	}

	private void OnItemUpdate(int itemId)
	{
		if (!MapAutoInteractionHandler.IsStart && itemId == Services.TiliId)
		{
			Refresh();
		}
	}

	private void OnProgressUpdated()
	{
		if (MapAutoInteractionHandler.IsStart)
		{
			Refresh(isRefreshTiliCost: false);
		}
	}

	protected override void OnDisableAndInited()
	{
		mEventDisposable.Dispose();
		if (Services.Player != null)
		{
			Services.Player.OnItemUnlocked -= new Action<ulong, int>(OnItemUnlocked);
			Services.Player.OnItemLocked -= new Action<ulong, int>(OnItemLocked);
			Services.Player.OnItemCountUpdate -= OnItemCountUpdate;
		}
		mAutoInteractionSupporter.OnProgressUpdated -= OnProgressUpdated;
		base.OnDisableAndInited();
	}

	private void Refresh(bool isRefreshTiliCost = true)
	{
		bool flag = IsCanSetTouchTimes();
		mIsCanSetTouchTimesStateSwitch.SetState(flag);
		mIsStartAutoInteractionStateSwitch.SetState(MapAutoInteractionHandler.IsStart);
		if (flag)
		{
			RefreshTouchTimesSlider();
		}
		else
		{
			((Selectable)mStartAutoInteractionBtn).interactable = true;
			((Selectable)mTouchTimesInputField).interactable = false;
			mTouchTimesInputField.text = mAutoInteractionSupporter.RemainingTouchTimes.ToString();
		}
		if (isRefreshTiliCost)
		{
			RefreshTiliCost();
		}
		mRefreshCallback?.Invoke();
	}

	private void RefreshTouchTimesSlider()
	{
		int num = CalcMaxTouchTimes();
		((Selectable)mStartAutoInteractionBtn).interactable = num > 0;
		long num2 = ((num < 1) ? 0 : TrackingAutoMath.Clamp(mSelectedTouchTimes, 1L, num));
		if (mAppliedMaxTouchTimes != num)
		{
			mAppliedMaxTouchTimes = num;
			mTouchTimesSlider.Init(1L, num, num2, 1L);
		}
		else if (mTouchTimesSlider.CurrentCount != num2)
		{
			mTouchTimesSlider.Slider.value = num2;
		}
	}

	private void RefreshTiliCost()
	{
		long tiliCost = mAutoInteractionSupporter.GetTiliCost(GetCurrentTouchTimes());
		mTiliProgess.Init(tiliCost, Services.Player.GetItemAmount(Services.TiliId), WorldItemProgress.ProgressType.Cost);
	}

	public int GetCurrentTouchTimes()
	{
		if (IsCanSetTouchTimes())
		{
			return (int)mTouchTimesSlider.CurrentCount;
		}
		return mAutoInteractionSupporter.RemainingTouchTimes;
	}

	private int CalcMaxTouchTimes()
	{
		long tiliCost = mAutoInteractionSupporter.TiliCost;
		if (tiliCost <= 0)
		{
			return mMaxNotCostTouchTimes;
		}
		return (int)Math.Min(Services.Player.GetItemAmount(Services.TiliId) / tiliCost, 2147483647L);
	}

	private void OnTouchTimesSliderChanged(long count)
	{
		if (count > 0)
		{
			mSelectedTouchTimes = count;
		}
		RefreshTiliCost();
		mRefreshCallback?.Invoke();
	}

	private bool IsCanSetTouchTimes()
	{
		if (MapAutoInteractionHandler.IsStart)
		{
			return false;
		}
		return mAutoInteractionSupporter.GetRemainCount() <= 0;
	}

	private void Instance_OnAutoInteractionStatesUpdated(AutoInteractionStatesUpdatedEventData autoInteractionStatesUpdatedEventData)
	{
		Refresh();
	}

	private void OnClickStartAutoInteractionBtn()
	{
		if (IsCanSetTouchTimes())
		{
			mAutoInteractionSupporter.SetHostingTouchTimes((int)mTouchTimesSlider.CurrentCount);
		}
		MapAutoInteractionHandler.Start(mAutoInteractionSupporter);
		Services.Close(((Component)this).gameObject);
	}

	private void OnClickStopAutoInteractionBtn()
	{
		MapAutoInteractionHandler.Stop();
		Services.Close(((Component)this).gameObject);
	}
}

}
