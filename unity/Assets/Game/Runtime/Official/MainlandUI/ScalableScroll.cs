// Fixed source current source; source math, serialized fields and update order retained.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MainlandUI
{
public class ScalableScroll : ScrollRect
{
	public struct ScalableScrollItemsEnumerator
	{
		private readonly List<ScalableScrollItem> mScalableScrollItems;
		public ScalableScrollItemsEnumerator(List<ScalableScrollItem> items) { mScalableScrollItems = items; }

		public List<ScalableScrollItem>.Enumerator GetEnumerator()
		{
			return mScalableScrollItems.GetEnumerator();
		}
	}

	public readonly struct OnScalingEventData
	{
		public readonly float Scale; public readonly Vector2 Pos;
		public OnScalingEventData(float scale, Vector2 pos) { Scale = scale; Pos = pos; }
	}

	[SerializeField]
	private List<ScalableScrollItem> mScalableScrollItems;

	[SerializeField]
	private float mZoomSensitivity = 5f;

	[SerializeField]
	private float mScaleDamping = 30f;

	[SerializeField]
	private float mLocateDurationScale = 0.3f;

	[NonSerialized]
	public float MinScale;

	[NonSerialized]
	public float MaxScale;

	private List<ScalableScrollItem> mAutoPickedItems;

	private Camera mUICam;

	private int mLocateTargetIndex = -1;

	private float mStartLocateScale;

	private Vector2 mStartLocatePos;

	private Vector2 mLocateTimeData;

	private float mTargetScale;

	private Vector2 mScaleFocusPos;

	private float mScalingVelocity;

	public bool Interactive = true;

	public IMainlandScalableInput InputOperationModule { get; set; }

	public event Action<ScalableScroll, OnScalingEventData> ScalingEvent;

	public bool IsDragging { get; private set; }

	private List<ScalableScrollItem> ScalableScrollItems
	{
		get
		{
			if (mScalableScrollItems != null && mScalableScrollItems.Count > 0)
			{
				return mScalableScrollItems;
			}
			if (mAutoPickedItems == null && (Object)(object)((ScrollRect)this).content != (Object)null)
			{
				mAutoPickedItems = new List<ScalableScrollItem>();
				mAutoPickedItems.AddRange(((Component)((ScrollRect)this).content).GetComponentsInChildren<ScalableScrollItem>(true));
			}
			return mAutoPickedItems;
		}
	}

	public int ScalableScrollItemsCount => ScalableScrollItems.Count;

	public float Scale
	{
		get
		{

			return ((Transform)((ScrollRect)this).content).localScale.x;
		}
	}

	protected override void OnEnable()
	{
		base.OnEnable();
		mUICam = InputOperationModule?.UiCamera ?? GetComponentInParent<Canvas>()?.rootCanvas.worldCamera;
		InputOperationModule?.HookOnZoom(OnZoomInput);
	}

	protected override void OnDisable()
	{
		IsDragging = false;
		InputOperationModule?.UnhookOnZoom(OnZoomInput);
		base.OnDisable();
	}

	public override void OnBeginDrag(PointerEventData eventData)
	{

		if (Interactive && (InputOperationModule?.TouchCount ?? Input.touchCount) <= 1)
		{
			base.OnBeginDrag(eventData);
			if ((int)eventData.button == 0)
			{
				IsDragging = true;
				StopScaling();
				StopLocating();
			}
		}
	}

	public override void OnEndDrag(PointerEventData eventData)
	{
		IsDragging = false;
		base.OnEndDrag(eventData);
	}

	protected override void LateUpdate()
	{
		Scaling();
		Locating();
		base.LateUpdate();
	}

	private void Locating()
	{









		if (mLocateTargetIndex >= 0)
		{
			ScalableScrollItem scalableScrollItem = ScalableScrollItems[mLocateTargetIndex];
			float num = ((mLocateTimeData.y > 0f) ? (1f - (mLocateTimeData.x - Time.time) / mLocateTimeData.y) : 1f);
			if (num >= 1f)
			{
				StopLocating();
			}
			float num2 = Mathf.Lerp(mStartLocateScale, scalableScrollItem.FocusScale, num);
			((Transform)((ScrollRect)this).content).localScale = new Vector3(num2, num2, ((Transform)((ScrollRect)this).content).localScale.z);
			ResizeScalableScrollItem();
			Vector2 val = Vector2.Lerp(mStartLocatePos, -CalculateLocalAnchoredPosFromRoot(((ScrollRect)this).content, scalableScrollItem.RectTransform), num);
			((ScrollRect)this).content.anchoredPosition = val;
			ScalingEvent?.Invoke(this, new OnScalingEventData(num2, val));
		}
	}

	private void Scaling()
	{




		if (!(mTargetScale <= 0f))
		{
			if (Mathf.Approximately(((Transform)((ScrollRect)this).content).localScale.x, mTargetScale))
			{
				SetScale(mTargetScale, mScaleFocusPos);
				StopScaling();
			}
			else
			{
				SetScale(Mathf.SmoothDamp(((Transform)((ScrollRect)this).content).localScale.x, mTargetScale, ref mScalingVelocity, mScaleDamping * Time.deltaTime), mScaleFocusPos);
			}
		}
	}

	private void ResizeScalableScrollItem()
	{






















		foreach (ScalableScrollItem scalableScrollItem in ScalableScrollItems)
		{
			if (!((Component)scalableScrollItem).gameObject.activeInHierarchy || !scalableScrollItem.AdaptiveSize)
			{
				continue;
			}
			((Component)scalableScrollItem).transform.localScale = new Vector3(scalableScrollItem.OriginScale.x / ((Transform)((ScrollRect)this).content).localScale.x, scalableScrollItem.OriginScale.y / ((Transform)((ScrollRect)this).content).localScale.y, scalableScrollItem.OriginScale.z);
			if (scalableScrollItem.IgnoreAdaptiveScaleNode != null)
			{
				int num = scalableScrollItem.IgnoreAdaptiveScaleNode.Length;
				for (int i = 0; i < num; i++)
				{
					RectTransform obj = scalableScrollItem.IgnoreAdaptiveScaleNode[i];
					Vector3 val = scalableScrollItem.IgnoreTransOriginScale[i];
					((Transform)obj).localScale = new Vector3(val.x * ((Transform)((ScrollRect)this).content).localScale.x, val.y * ((Transform)((ScrollRect)this).content).localScale.y, val.z);
				}
			}
			if (scalableScrollItem.IgnoreAdaptivePosNode != null)
			{
				int num2 = scalableScrollItem.IgnoreAdaptivePosNode.Length;
				for (int j = 0; j < num2; j++)
				{
					RectTransform obj2 = scalableScrollItem.IgnoreAdaptivePosNode[j];
					Vector3 val2 = scalableScrollItem.IgnoreTransOriginPos[j];
					((Transform)obj2).localPosition = new Vector3(val2.x * ((Transform)((ScrollRect)this).content).localScale.x, val2.y * ((Transform)((ScrollRect)this).content).localScale.y, val2.z);
				}
			}
		}
	}

	public override void StopMovement()
	{
		base.StopMovement();
		StopScaling();
		StopLocating();
	}

	private void StopScaling()
	{


		mTargetScale = 0f;
		mScaleFocusPos = Vector2.zero;
		mScalingVelocity = 0f;
	}

	private void StopLocating()
	{
		mLocateTargetIndex = -1;
	}

	private void OnZoomInput(OnGlobalZoomResult result)
	{



		if (Interactive && !IsDragging)
		{
			float x = ((Transform)((ScrollRect)this).content).localScale.x;
			mTargetScale = Mathf.Clamp(x * (1f - result.ZoomFactor * mZoomSensitivity), MinScale, MaxScale);
			mScaleFocusPos = result.ScreenPos;
			StopLocating();
		}
	}

	public ScalableScrollItemsEnumerator ForeachScalableScrollItems()
	{
		return new ScalableScrollItemsEnumerator(ScalableScrollItems);
	}

	public ScalableScrollItem GetScalableScrollItem(int index)
	{
		if (index < 0 || index >= ScalableScrollItems.Count)
		{
			return null;
		}
		return ScalableScrollItems[index];
	}

	public void LocateScalableScrollItem(int index, bool immediately = true)
	{







		if (index >= 0 && index < ScalableScrollItems.Count)
		{
			base.StopMovement();
			mLocateTargetIndex = index;
			mStartLocatePos = ((ScrollRect)this).content.anchoredPosition;
			mStartLocateScale = ((Transform)((ScrollRect)this).content).localScale.x;
			if (immediately)
			{
				mLocateTimeData = new Vector2(Time.time, 0f);
				return;
			}
			ScalableScrollItem scalableScrollItem = ScalableScrollItems[index];
			float num = Mathf.Abs(mStartLocateScale - scalableScrollItem.FocusScale) * mLocateDurationScale;
			mLocateTimeData = new Vector2(Time.time + num, num);
		}
	}

	public void SetPos(Vector2 pos)
	{

		((ScrollRect)this).content.anchoredPosition = pos;
		base.StopMovement();
	}

	public void SetScale(float scale)
	{




		scale = Mathf.Clamp(scale, MinScale, MaxScale);
		((Transform)((ScrollRect)this).content).localScale = new Vector3(scale, scale, ((Transform)((ScrollRect)this).content).localScale.z);
		ResizeScalableScrollItem();
		base.StopMovement();
		ScalingEvent?.Invoke(this, new OnScalingEventData(((Transform)((ScrollRect)this).content).localScale.x, ((ScrollRect)this).content.anchoredPosition));
	}

	public void SetScale(float scale, Vector2 focusPos)
	{






















		Vector2 val = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle(((ScrollRect)this).content, focusPos, mUICam, out val);
		((Transform)((ScrollRect)this).content).localScale = new Vector3(scale, scale, ((Transform)((ScrollRect)this).content).localScale.z);
		ResizeScalableScrollItem();
		Vector2 val2 = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle(((ScrollRect)this).content, focusPos, mUICam, out val2);
		Vector2 val3 = (-(((ScrollRect)this).viewport.anchoredPosition - ((ScrollRect)this).content.anchoredPosition) / (Vector2)(((Transform)((ScrollRect)this).content).localScale) + val2 - val) * (Vector2)(((Transform)((ScrollRect)this).content).localScale);
		((ScrollRect)this).content.anchoredPosition = val3;
		ScalingEvent?.Invoke(this, new OnScalingEventData(((Transform)((ScrollRect)this).content).localScale.x, val3));
	}

	public static Vector2 CalculateLocalPosFromRoot(RectTransform rootRectTrans, RectTransform targetRectTrans)
	{



















		Vector2 val = (Vector2)(((Transform)targetRectTrans).localPosition);
		RectTransform val2 = (RectTransform)((Transform)targetRectTrans).parent;
		while ((Object)(object)val2 != (Object)null)
		{
			if ((Object)(object)val2 == (Object)(object)rootRectTrans)
			{
				return val;
			}
			val *= (Vector2)(((Transform)val2).localScale);
			val += (Vector2)(((Transform)val2).localPosition);
			val2 = (RectTransform)((Transform)val2).parent;
		}
		return Vector2.zero;
	}

	public static Vector2 CalculateLocalAnchoredPosFromRoot(RectTransform rootRectTrans, RectTransform targetRectTrans)
	{


















































		Vector2 val = CalculateLocalPosFromRoot(rootRectTrans, targetRectTrans);
		Rect rect = rootRectTrans.rect;
		Vector2 min = rect.min;
		Vector2 anchorMin = targetRectTrans.anchorMin;
		rect = rootRectTrans.rect;
		Vector2 val2 = min + Vector2.Scale(anchorMin, rect.size);
		rect = targetRectTrans.rect;
		Vector2 val3 = rect.min + val - val2;
		rect = rootRectTrans.rect;
		Vector2 max = rect.max;
		Vector2 val4 = Vector2.one - targetRectTrans.anchorMax;
		rect = rootRectTrans.rect;
		Vector2 val5 = max - Vector2.Scale(val4, rect.size);
		rect = targetRectTrans.rect;
		Vector2 val6 = rect.max + val - val5 - val3;
		return (val3 + Vector2.Scale(val6, targetRectTrans.pivot)) * (Vector2)(((Transform)rootRectTrans).localScale);
	}
}
}
