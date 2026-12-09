using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using IInputOperationModule = Zjcs.Official.HomeCamera.InputOperationModule;
using InputOperationLayer = Zjcs.Official.HomeCamera.InputOperationLayer;
namespace Zjcs.Official.StoryMasks
{
using UnityEngine;
using UnityEngine.UI;

public enum StoryRegisterKeyType { UI, SceneObject }
public class DragGuide : MonoBehaviour
{
	private const int kPlaySpeed = 60;

	[SerializeField]
	private GameObject mArrow;

	[SerializeField]
	private GameObject mFinger;

	[SerializeField]
	private GameObject mTargetRing;

	[Header("每次拖动间隔")]
	[SerializeField]
	private float mWaitPlayDeltaTime = 1f;

	[SerializeField]
	private float mSpeed = 1f;

	[SerializeField]
	private AnimationCurve mFingerAlphaCurve;

	protected Canvas mCanvas;

	private bool mActive;

	private Vector3 mSrcUiWorldPos = Vector3.zero;

	private Vector3 mTargetUiWorldPos = Vector3.zero;

	private Vector3 mFingerMoveDistPerFrame = Vector3.zero;

	private float mArrowWidthAddPerFrame;

	private float mCurProcessFrameCount;

	private RectTransform mArrowRect;

	private Image mFingerImg;

	private float mWaitForSeconds;

	private bool mIsShowArrow = true;

	private bool mIsShowRing = true;

	public Canvas Canvas
	{
		get
		{
			if ((Object)(object)mCanvas == (Object)null)
			{
				mCanvas = ((Component)this).GetComponentInParent<Canvas>();
			}
			return mCanvas;
		}
	}

	private void Awake()
	{
		mArrowRect = mArrow.GetComponent<RectTransform>();
		mFingerImg = mFinger.GetComponent<Image>();
	}

	private void Update()
	{
		if (!mActive)
		{
			return;
		}
		if (mCurProcessFrameCount >= 60f)
		{
			mWaitForSeconds += Time.deltaTime;
			if (mWaitForSeconds <= mWaitPlayDeltaTime)
			{
				return;
			}
			mCurProcessFrameCount = 0f;
			mWaitForSeconds = 0f;
		}
		mCurProcessFrameCount += mSpeed;
		ProcessGuide();
	}

	private void ProcessGuide()
	{









		mArrowRect.sizeDelta = new Vector2(mCurProcessFrameCount * mArrowWidthAddPerFrame, mArrowRect.sizeDelta.y);
		mFinger.transform.position = mSrcUiWorldPos + mFingerMoveDistPerFrame * mCurProcessFrameCount;
		Color color = ((Graphic)mFingerImg).color;
		color.a = mFingerAlphaCurve.Evaluate(mCurProcessFrameCount / 60f);
		((Graphic)mFingerImg).color = color;
	}

	public void Restart()
	{
		mActive = true;
		SetGuideShowState(show: true);
		mArrow.SetActive(mIsShowArrow);
		mTargetRing.SetActive(mIsShowRing);
	}

	public void Stop()
	{
		mActive = false;
		SetGuideShowState(show: false);
	}

	public void Active(Transform src, StoryRegisterKeyType srcType, Transform target, StoryRegisterKeyType targetType, bool isShowRing = true, bool isShowArrow = true)
	{



































		mIsShowRing = isShowRing;
		mIsShowArrow = isShowArrow;
		SetGuideShowState(show: true);
		Vector3 position = ((Component)src).transform.position;
		Vector3 position2 = ((Component)target).transform.position;
		mSrcUiWorldPos = GetPostion(position, srcType);
		mTargetUiWorldPos = GetPostion(position2, targetType);
		mTargetRing.transform.position = mTargetUiWorldPos;
		mFinger.transform.position = mSrcUiWorldPos;
		mArrow.transform.position = mSrcUiWorldPos;
		Vector3 val = mTargetUiWorldPos - mSrcUiWorldPos;
		float num = Mathf.Atan2(val.y, val.x) * 57.29578f;
		mArrow.transform.rotation = Quaternion.Euler(0f, 0f, num);
		mArrowRect.sizeDelta = new Vector2(1f, mArrowRect.sizeDelta.y);
		RectTransform component = ((Component)Canvas).GetComponent<RectTransform>();
		Vector2 val2 = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle(component, (Vector2)(mSrcUiWorldPos), (Camera)null, out val2);
		Vector2 val3 = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle(component, (Vector2)(mTargetUiWorldPos), (Camera)null, out val3);
		float num2 = Vector3.Distance((Vector2)(val2), (Vector2)(val3));
		mArrowWidthAddPerFrame = num2 / 60f;
		mFingerMoveDistPerFrame = (mTargetUiWorldPos - mSrcUiWorldPos) / 60f;
		mArrow.SetActive(isShowArrow);
		mTargetRing.SetActive(isShowRing);
		mCurProcessFrameCount = 0f;
		mActive = true;
	}

	private static Vector3 WorldToUIPos(Vector3 pos, Canvas canvas)
    {
        Rect pixelRect = canvas.pixelRect;
        Vector3 view = Camera.main.WorldToViewportPoint(pos);
        Vector3 local = new Vector3(pixelRect.width / canvas.scaleFactor * (view.x - 0.5f),
            pixelRect.height / canvas.scaleFactor * (view.y - 0.5f), 0f);
        return canvas.transform.TransformPoint(local);
    }

	private Vector3 GetPostion(Vector3 pos, StoryRegisterKeyType type)
	{









		if (StoryRegisterKeyType.SceneObject == type)
		{
			return WorldToUIPos(pos, Canvas);
		}
		Camera uiCamera = StoryMaskProjection.GetUiCamera(this);
		Vector2 val = RectTransformUtility.WorldToScreenPoint(uiCamera, pos);
		Transform transform = ((Component)this).transform;
		Vector2 val2 = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)(object)((transform is RectTransform) ? transform : null), val, uiCamera, out val2);
		return ((Component)this).transform.TransformPoint((Vector2)(val2));
	}

	public void Inactive()
	{
		mActive = false;
		SetGuideShowState(show: false);
	}

	private void SetGuideShowState(bool show)
	{
		mArrow.SetActive(show);
		mFinger.SetActive(show);
		mTargetRing.SetActive(show);
	}

	public DragGuide()
	{






	}
}

}
