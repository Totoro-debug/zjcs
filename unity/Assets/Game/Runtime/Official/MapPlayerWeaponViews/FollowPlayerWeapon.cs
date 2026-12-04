// Complete selected original body; see current map-player-weapon-views receipt.
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StorySourceFade;
using Spine.Unity;
using Object = UnityEngine.Object;
using UnityEngine;

namespace Zjcs.Official.MapPlayerWeaponViews
{
public class FollowPlayerWeapon : PlayerWeapon
{
	public MyTransform FollowTarget;

	public SkeletonRendererFade SkeletonRendererFade;

	public float Duration = 0.5f;

	private Vector3 mLeftPos;

	private Vector3 mRightPos;

	private float mDistance;

	private bool mMoving;

	private Vector3 mMoveFrom;

	private Vector3 mMoveTo;

	private float mMoveTimer;

	private float mMoveDuration;

	private bool mInit;

	private void Awake()
	{
		FollowTarget.OnScaleUpdated += OnScaleUpdate;
		mRightPos = ((Component)this).transform.localPosition;
		mLeftPos = new Vector3(0f - mRightPos.x, mRightPos.y, mRightPos.z);
		mDistance = mLeftPos.x * 2f;
		mInit = mProfession != (int)Profession.None;
		OnScaleUpdate(FollowTarget);
	}

	protected override void OnDestroy()
	{
		if ((bool)FollowTarget)
		{
			FollowTarget.OnScaleUpdated -= OnScaleUpdate;
		}
		base.OnDestroy();
	}

	public override void RefreshAppearance(Sex sex, int profession, AppearanceRuntimeData data)
	{
		base.RefreshAppearance(sex, profession, data);
		mInit = true;
		if ((Object)(object)SkeletonRendererFade != (Object)null)
		{
			SkeletonRendererFade.SetSkeletonRenderer((ISkeletonComponent)SkeletonComponent);
		}
		OnScaleUpdate(FollowTarget);
	}

	private void OnScaleUpdate(MyTransform myTransform)
	{
		if (mInit)
		{
			bool flag = myTransform.Scale.x > 0f;
			Transform val = ((SkeletonComponent != null) ? ((Component)SkeletonComponent).transform : ((Component)this).transform);
			Vector3 localScale = val.localScale;
			localScale.x = Mathf.Abs(localScale.x) * (float)(flag ? 1 : (-1));
			val.localScale = localScale;
			Vector3 val2 = mLeftPos;
			Vector3 to = mRightPos;
			float duration = (((Component)this).transform.localPosition.x - mRightPos.x) / mDistance * Duration;
			SetDir(flag, mProfession);
			StartMove(val2, to, duration);
		}
	}

	private void Update()
	{
		if (mMoving)
		{
			Transform transform = ((Component)this).transform;
			mMoveTimer -= Time.deltaTime;
			float num = 1f - mMoveTimer / mMoveDuration;
			transform.localPosition = Vector3.Lerp(mMoveFrom, mMoveTo, num);
			if (mMoveTimer <= 0f)
			{
				transform.localPosition = mMoveTo;
				mMoving = false;
			}
		}
	}

	private void StartMove(Vector3 from, Vector3 to, float duration)
	{
		mMoveDuration = (mMoveTimer = duration);
		mMoveFrom = from;
		mMoveTo = to;
		mMoving = true;
	}
}

}
