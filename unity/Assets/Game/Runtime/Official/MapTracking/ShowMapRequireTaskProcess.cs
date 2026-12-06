using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class ShowMapRequireTaskProcess : UIBase, IShowMapRequire
{
	public ITrackingPanelServices Services { get; set; }
	public Image Image;

	public MultiLanguageText CountText;

	public GameObject Content;

	public Button CancelBtn;

	[SerializeField]
	private Button mNextBtn;

	[SerializeField]
	private Slider mSlider;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<bool> mIsEnoughStateSwitcher;

	[SerializeField]
	private float mSliderUpdateTime = 1f;

	[SerializeField]
	private GameObject mEffectObj;

	[SerializeField]
	private Button mAutoInteractionBtn;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<bool> mIsAutoInteractionStateSwitcher;

	private float mUpdateUseTime;

	private string mIcon;

	private long mTaskId;

	private long mTarget;

	private long mCurrent;

	private long mSliderStartValue;

	private Action<bool> mOnRequireCompleted;

	private Action mOnSwitchNextArea;

	private int mMonsterId;

	private bool mIsContinueAutoInteractionToEnd;

	private HashSet<int> mAutoInteractionTargetSet;

	private TrackingAutoKillRequest mTrackingAutoKillRequest;

	private MapEntityGuiderData mData;

	private bool mIsShow;

	private TrackingDisposableBag mDisposableBag;
	private ITrackingAutoInteraction MapAutoInteractionHandler => Services.AutoInteraction;
	public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public ITrackingResources ResourceLoader { get; set; }

	private void Awake()
	{
		((UnityEvent)CancelBtn.onClick).AddListener((UnityAction)OnCancelBtnClicked);
		((UnityEvent)mNextBtn.onClick).AddListener((UnityAction)OnClickNextBtn);
		((UnityEvent)mAutoInteractionBtn.onClick).AddListener((UnityAction)OnClickAutoInteractionBtn);
		mAutoInteractionTargetSet = new HashSet<int>(Services.PublicMonsterEntities);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.Player.OnTaskUpdate += MainPlayer_OnTaskUpdate;
		Services.Player.OnTaskAdd += MainPlayer_OnTaskUpdate;
		Services.Player.OnTaskRemove += MainPlayer_OnTaskRemove;
		mDisposableBag = default;
		mDisposableBag.Add(Services.SubscribeAutoState(Instance_OnAutoInteractionStatesUpdated));
		OnEnableInit();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.Player != null)
		{
			Services.Player.OnTaskUpdate -= MainPlayer_OnTaskUpdate;
			Services.Player.OnTaskAdd -= MainPlayer_OnTaskUpdate;
			Services.Player.OnTaskRemove -= MainPlayer_OnTaskRemove;
		}
		mDisposableBag.Dispose();
		mEffectObj.SetActive(false);
		base.OnDisableAndInited();
	}

	protected override void OnDestroy()
	{
		base.OnDestroy();
		mOnRequireCompleted = null;
	}

	public void Show(MapEntityGuiderData data, Action<bool> OnRequireCompleted, Action OnSwitchNextArea)
	{
		if (data is MapEntityGuiderTaskMonsterData mapEntityGuiderTaskMonsterData)
		{
			mData = data;
			mMonsterId = mapEntityGuiderTaskMonsterData.MonsterId;
			Show(mapEntityGuiderTaskMonsterData.Icon, mapEntityGuiderTaskMonsterData.TaskData.TaskId, OnRequireCompleted, OnSwitchNextArea);
		}
	}

	public void Show(string icon, long taskId, Action<bool> OnRequireCompleted, Action OnSwitchNextArea)
	{
		mIsShow = true;
		Content.SetActive(true);
		InitWrapper(() =>
		{
			mIcon = icon;
			mTaskId = taskId;
			mOnRequireCompleted = OnRequireCompleted;
			mOnSwitchNextArea = OnSwitchNextArea;
		});
	}

	public void Hide()
	{
		if (mIsShow)
		{
			mIsShow = false;
			Content.SetActive(false);
			mTaskId = 0L;
			DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapMonsterGuiderData);
			mOnRequireCompleted = null;
			mOnSwitchNextArea = null;
			ResetInitState();
		}
	}

	private void OnEnableInit()
	{
		mIsAutoInteractionStateSwitcher.SetState(MapAutoInteractionHandler.IsStart);
		((Component)mAutoInteractionBtn).gameObject.SetActive(!Services.Player.AutoInteractionLimited);
		Image.sprite = TrackingResources.AddSprite(ResourceLoader, mIcon, ref mDisposableBag).Result;
		if (Services.Player.GetTaskData(mTaskId) != null)
		{
			Content.SetActive(true);
			UpdateProcess(instant: true);
		}
		else
		{
			Hide();
		}
	}

	private void Update()
	{
		if (((Behaviour)this).isActiveAndEnabled && mSliderStartValue < mCurrent)
		{
			if (mUpdateUseTime >= mSliderUpdateTime)
			{
				EndUpdateSlider();
				return;
			}
			mUpdateUseTime += Time.deltaTime;
			mSlider.value = Mathf.Lerp((float)mSliderStartValue, (float)mCurrent, mUpdateUseTime / mSliderUpdateTime);
		}
	}

	private void MainPlayer_OnTaskUpdate(ITrackingTask obj)
	{
		if (obj.TaskId == mTaskId)
		{
			ShowEffectObj();
			UpdateProcess();
		}
	}

	private void MainPlayer_OnTaskRemove(long taskId)
	{
		if (taskId == mTaskId)
		{
			Hide();
		}
	}

	private void UpdateProcess(bool instant = false)
	{
		(long current, long target) progress = Services.Player.GetTaskData(mTaskId).GetProgress();
		long item = progress.current;
		long item2 = progress.target;
		mCurrent = item;
		mTarget = item2;
		mIsEnoughStateSwitcher.SetState(mCurrent >= mTarget);
		object obj = CultureNumberArg.Compact(mCurrent);
		object obj2 = CultureNumberArg.Compact(mTarget);
		CountText.Format(obj, obj2);
		mUpdateUseTime = 0f;
		mSlider.minValue = 0f;
		mSlider.maxValue = item2;
		if (instant)
		{
			EndUpdateSlider();
		}
		if (mOnRequireCompleted != null && mCurrent >= mTarget)
		{
			mOnRequireCompleted(obj: true);
			mOnRequireCompleted = null;
			AutoStopAutoInteraction();
		}
	}

	private void EndUpdateSlider()
	{
		mUpdateUseTime = mSliderUpdateTime;
		mSliderStartValue = mCurrent;
		mSlider.value = mSliderStartValue;
	}

	private void OnCancelBtnClicked()
	{
		MapAutoInteractionHandler.Stop();
		DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapMonsterGuiderData);
	}

	private void OnClickNextBtn()
	{
		mOnSwitchNextArea?.Invoke();
		MapAutoInteractionHandler.Stop();
	}

	private void ShowEffectObj()
	{
		if (mEffectObj.activeSelf)
		{
			mEffectObj.SetActive(false);
		}
		mEffectObj.SetActive(true);
	}

	private void AutoStopAutoInteraction()
	{
		if (!mIsContinueAutoInteractionToEnd)
		{
			MapAutoInteractionHandler.Stop();
		}
	}

	private void Instance_OnAutoInteractionStatesUpdated(AutoInteractionStatesUpdatedEventData autoInteractionStatesUpdatedEventData)
	{
		mIsAutoInteractionStateSwitcher.SetState(autoInteractionStatesUpdatedEventData.IsStart);
	}

	private void OnClickAutoInteractionBtn()
	{
		if (MapAutoInteractionHandler.IsStart)
		{
			Services.AutoInteraction.OpenKillDialog(null);
			return;
		}
		int area = mData.AreaList[mData.Index];
		long requireCount = Math.Max(0L, mTarget - mCurrent);
		mTrackingAutoKillRequest = new TrackingAutoKillRequest(mAutoInteractionTargetSet, mTaskId, requireCount, mMonsterId, area);
		Services.AutoInteraction.OpenKillDialog(mTrackingAutoKillRequest);
	}
}

}
