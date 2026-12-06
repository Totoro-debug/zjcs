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

public class ShowMapRequireItemCount : UIBase, IShowMapRequire
{
	public ITrackingPanelServices Services { get; set; }
	public enum State
	{
		NoRequire,
		NoEnough,
		Enough
	}

	public Image Image;

	public MultiLanguageText ItemCountText;

	public GameObject Content;

	public Button CancelBtn;

	[SerializeField]
	private Button mNextBtn;

	[SerializeField]
	private Slider mSlider;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<State> mStateSwitcher;

	[SerializeField]
	private float mSliderUpdateTime = 1f;

	[SerializeField]
	private GameObject mEffectObj;

	[SerializeField]
	private Button mAutoInteractionBtn;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<bool> mIsAutoInteractionStateSwitcher;

	private float mUpdateUseTime;

	private int mItemId;

	private long mRequireCount;

	private long mItemCount;

	private long mSliderStartValue;

	private Action<bool> mOnRequireCompleted;

	private Action mOnSwitchNextArea;

	private HashSet<int> mAutoInteractionTargetSet = new HashSet<int>();

	private TrackingItemLocation mAutoInteractionItemEntityLocationInfo;

	private MapEntityGuiderData mMapEntityGuiderData;

	private TrackingAutoTouchRequest mTrackingAutoTouchRequest;

	private TrackingDisposableBag mDisposableBag;

	private bool mIsShow;
	private ITrackingAutoInteraction MapAutoInteractionHandler => Services.AutoInteraction;
	public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public ITrackingResources ResourceLoader { get; set; }

	protected void Awake()
	{
		((UnityEvent)CancelBtn.onClick).AddListener((UnityAction)OnCancelBtnClicked);
		((UnityEvent)mNextBtn.onClick).AddListener((UnityAction)OnClickNextBtn);
		((UnityEvent)mAutoInteractionBtn.onClick).AddListener((UnityAction)OnClickAutoInteractionBtn);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		mDisposableBag = default;
		mDisposableBag.Add(Services.SubscribeAutoState(Instance_OnAutoInteractionStatesUpdated));
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.Player != null)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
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
		mMapEntityGuiderData = data;
		if (data is MapEntityGuiderItemData mapEntityGuiderItemData)
		{
			Show(mapEntityGuiderItemData.ItemId, mapEntityGuiderItemData.RequireCount, OnRequireCompleted, OnSwitchNextArea);
		}
	}

	public void Show(int itemId, long requireCount, Action<bool> OnRequireCompleted, Action OnSwitchNextArea)
	{
		mIsShow = true;
		Content.SetActive(true);
		InitWrapper(() =>
		{
			mItemId = itemId;
			mRequireCount = requireCount;
			mOnRequireCompleted = OnRequireCompleted;
			mOnSwitchNextArea = OnSwitchNextArea;
			mSlider.maxValue = mRequireCount;
			mSlider.minValue = 0f;
		});
	}

	public void Hide()
	{
		if (mIsShow)
		{
			mIsShow = false;
			Content.SetActive(false);
			mRequireCount = 0L;
			DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapItemGuiderData);
			mMapEntityGuiderData = null;
			mOnRequireCompleted = null;
			mOnSwitchNextArea = null;
		}
	}

	private void Refresh()
	{
		Content.SetActive(true);
		TrackingItemInfo itemInfo = Services.Facts.Item(mItemId);
		Image.sprite = TrackingResources.AddSprite(ResourceLoader, itemInfo.Icon, ref mDisposableBag).Result;
		if ((Object)(object)Image.sprite == (Object)null)
		{
			Image.sprite = Services.ItemIconConfig.GetQualityBgImage((Quality)itemInfo.Quality);
		}
		mIsAutoInteractionStateSwitcher.SetState(MapAutoInteractionHandler.IsStart);
		((Component)mAutoInteractionBtn).gameObject.SetActive(!Services.Player.AutoInteractionLimited);
		UpdateItemCount(isInstance: true);
	}

	private void Update()
	{
		if (((Behaviour)this).isActiveAndEnabled && mSliderStartValue < mItemCount)
		{
			if (mUpdateUseTime >= mSliderUpdateTime)
			{
				EndUpdateSlider();
				return;
			}
			mUpdateUseTime += Time.deltaTime;
			mSlider.value = Mathf.Lerp((float)mSliderStartValue, (float)mItemCount, mUpdateUseTime / mSliderUpdateTime);
		}
	}

	private void MainPlayer_OnItemCountUpdate(TrackingPlayerItem itemData, long preCount, object sourceData)
	{
		if (mItemId == itemData.Id)
		{
			ShowEffectObj();
			UpdateItemCount();
		}
	}

	private void UpdateItemCount(bool isInstance = false)
	{
		mItemCount = Services.Player.GetItemAmount(mItemId);
		if (mRequireCount <= 0)
		{
			mStateSwitcher.SetState(State.NoRequire);
		}
		else if (mItemCount >= mRequireCount)
		{
			mStateSwitcher.SetState(State.Enough);
		}
		else
		{
			mStateSwitcher.SetState(State.NoEnough);
		}
		object obj = CultureNumberArg.Compact(mItemCount);
		ItemCountText.Format(obj, mRequireCount);
		mUpdateUseTime = 0f;
		if (isInstance)
		{
			EndUpdateSlider();
		}
		if (mRequireCount > 0 && mItemCount >= mRequireCount)
		{
			mOnRequireCompleted?.Invoke(obj: true);
			mOnRequireCompleted = null;
		}
	}

	private void EndUpdateSlider()
	{
		mUpdateUseTime = mSliderUpdateTime;
		mSliderStartValue = mItemCount;
		mSlider.value = mSliderStartValue;
	}

	private void OnCancelBtnClicked()
	{
		MapAutoInteractionHandler.Stop();
		DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapItemGuiderData);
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

	private void Instance_OnAutoInteractionStatesUpdated(AutoInteractionStatesUpdatedEventData autoInteractionStatesUpdatedEventData)
	{
		mIsAutoInteractionStateSwitcher.SetState(autoInteractionStatesUpdatedEventData.IsStart);
	}

	private void OnClickAutoInteractionBtn()
	{
		if (MapAutoInteractionHandler.IsStart)
		{
			Services.AutoInteraction.OpenTouchDialog(null, mRequireCount);
			return;
		}
		mAutoInteractionItemEntityLocationInfo = Services.ItemLocation(mItemId);
		mAutoInteractionTargetSet.Clear();
		mAutoInteractionTargetSet.UnionWith(mAutoInteractionItemEntityLocationInfo.EntityIds);
		mTrackingAutoTouchRequest = CreateTrackingAutoTouchRequest();
		Services.AutoInteraction.OpenTouchDialog(mTrackingAutoTouchRequest, mRequireCount);
	}

	private TrackingAutoTouchRequest CreateTrackingAutoTouchRequest()
	{
		long requireCount = Math.Max(0L, mRequireCount - mItemCount);
		int area = mMapEntityGuiderData.AreaList[mMapEntityGuiderData.Index];
		if (mAutoInteractionItemEntityLocationInfo.EntityStageIds.Count > 0)
		{
			return new TrackingAutoTouchRequest(mAutoInteractionTargetSet, requireCount, mItemId, area, true);
		}
		return new TrackingAutoTouchRequest(mAutoInteractionTargetSet, requireCount, mItemId, area, false);
	}
}

}
