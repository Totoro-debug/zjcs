// Selected original decoration view; explicit existing camera/input services.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeDecorationUI
{

public class HomeViewController : MonoBehaviour
{
	public Slider Slider;

	public float BackOriginalDuration = 0.3f;

	private HomeViewControlData mControlData;

	private DragControllerBase mDragController;

	private float mOriginViewSize;

	private Vector3 mOriginViewPos;

	private Bounds mCurrentBorderBounds;

	private bool mCameraHorizontal;

	private bool mCameraVertical;

	private bool mInteractable = true;

	private bool mInFocusing;

	private Action mFocusedCallback;

	private float mTimer;

	private float mDuration;

	private Vector3 mStartPos;

	private float mStartViewSize;

	private Vector3 mEndPos;

	private float mEndViewSize;

	public ICameraControlManager CameraControlManager { get; set; }

	public IInputOperationModule InputOperationModule { get; set; }

	private CameraControlBrain ControlBrain => CameraControlManager.ControlBrain;

	private void OnDisable()
	{
		ResetView();
	}

	private void Update()
	{
		if (mInFocusing)
		{
			mTimer += Time.deltaTime;
			float num = Mathf.Clamp(mTimer / mDuration, 0f, 1f);
			Vector3 pos = Vector3.Lerp(mStartPos, mEndPos, num);
			float viewSize = Mathf.Lerp(mStartViewSize, mEndViewSize, num);
			ControlBrain.SetViewSize(viewSize);
			ControlBrain.SetViewPos(pos);
			UpdateSliderValue();
			if (mTimer >= mDuration)
			{
				SetFocusing(inFocusing: false);
				mFocusedCallback?.Invoke();
			}
		}
	}

	public void InitView(HomeViewControlData data, DragControllerBase dragController)
	{
		if (mControlData != data)
		{
			if (mControlData != null)
			{
				ResetView();
			}
			InputOperationModule.HookOnInput<OnGlobalZoomResult>(OnGlobalZoom);
			if ((Object)(object)Slider != (Object)null)
			{
				((UnityEvent<float>)(object)Slider.onValueChanged).AddListener((UnityAction<float>)OnSliderValueChanged);
			}
			mControlData = data;
			mDragController = dragController;
			CacheOriginalData();
			UpdateSliderValue();
			Bounds targetBounds = dragController.Data.TargetBounds;
			targetBounds.extents += mControlData.ViewBoundExtendOffset;
			dragController.SetBorderBounds(targetBounds);
			dragController.Data.Horizontal = mControlData.Horizontal;
			dragController.Data.Vertical = mControlData.Vertical;
		}
	}

	public void ResetView()
	{
		if (mControlData != null)
		{
			InputOperationModule.UnhookOnInput<OnGlobalZoomResult>(OnGlobalZoom);
			if ((Object)(object)Slider != (Object)null)
			{
				((UnityEvent<float>)(object)Slider.onValueChanged).RemoveListener((UnityAction<float>)OnSliderValueChanged);
			}
			DragControllerBase dragControllerBase = mDragController;
			if ((Object)(object)dragControllerBase != (Object)null)
			{
				dragControllerBase.SetBorderBounds(mCurrentBorderBounds);
				dragControllerBase.Data.Horizontal = mCameraHorizontal;
				dragControllerBase.Data.Vertical = mCameraVertical;
			}
			ControlBrain.SetViewSize(mOriginViewSize);
			ControlBrain.SetViewPos(mOriginViewPos);
			mControlData = null;
			mDragController = null;
			SetFocusing(inFocusing: false);
		}
	}

	public void SetInteractable(bool interactable)
	{
		mInteractable = interactable;
		UpdateSliderInteractable();
	}

	private void SetFocusing(bool inFocusing)
	{
		mInFocusing = inFocusing;
		UpdateSliderInteractable();
	}

	private void UpdateSliderInteractable()
	{
		if ((Object)(object)Slider != (Object)null)
		{
			((Selectable)Slider).interactable = mInteractable && !mInFocusing;
		}
	}

	public void FocusToTarget(Vector3 targetPos, float viewSize, float duration, Action callback = null)
	{
		if (duration <= 0f)
		{
			Debug.LogError($"持续时间：{duration},必须大于0");
		}
		else
		{
			mFocusedCallback = callback;
			SetFocusing(inFocusing: true);
			mTimer = 0f;
			mDuration = duration;
			mStartPos = ControlBrain.GetViewPos();
			mStartViewSize = ControlBrain.GetViewSize();
			mEndPos = targetPos;
			mEndViewSize = viewSize;
		}
	}

	public void BackOriginal(Action callback = null)
	{
		FocusToTarget(mOriginViewPos, mOriginViewSize, BackOriginalDuration, callback);
	}

	private void UpdateSliderValue()
	{
		float valueWithoutNotify = (ControlBrain.GetViewSize() - mControlData.ViewSizeMin) / mControlData.ViewSizeMax;
		if ((Object)(object)Slider != (Object)null)
		{
			Slider.SetValueWithoutNotify(valueWithoutNotify);
		}
	}

	private void CacheOriginalData()
	{
		DragControllerBase dragControllerBase = mDragController;
		mOriginViewSize = ControlBrain.GetViewSize();
		mOriginViewPos = ControlBrain.GetViewPos();
		mCameraHorizontal = dragControllerBase.Data.Horizontal;
		mCameraVertical = dragControllerBase.Data.Vertical;
		mCurrentBorderBounds = dragControllerBase.Data.BorderBounds;
	}

	private void OnGlobalZoom(OnGlobalZoomResult result)
	{
		if (mInteractable && !mInFocusing && (Object)(object)Slider != (Object)null)
		{
			float val = Slider.value + result.ZoomFactor * mControlData.ZoomFactor;
			Slider.value = HomeDecorationViewMath.Clamp(val, 0f, 1f);
		}
	}

	private void OnSliderValueChanged(float value)
	{
		SetView(value);
	}

	private void SetView(float scale)
	{
		float viewSize = mControlData.ViewSizeMin + scale * mControlData.ViewDistance;
		ControlBrain.SetViewSize(viewSize);
	}
}

}
