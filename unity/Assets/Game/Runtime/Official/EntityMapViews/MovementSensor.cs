// Original current client body; see current-entity-map-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using System;
using UnityEngine;

using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
public class MovementSensor
{
	private const float kUpdateRate = 0.05f;

	private Action mOnStartMoving;

	private Action mOnStopMoving;

	private Action<GroundType> mOnStandingGroundChanged;

	private Action<Vector2> mOnMovingDirectionChanged;

	private Transform mTransform;

	private IMapMovementContainer mMyContainerHandler;

	private float mGridSqrMagnitude = 1f;

	private bool mMoving;

	private Vector2 mLastPos;

	private Vector2 mLastMovingDir;

	private int mLastGridMask;

	private float mUpdateTick;

	private bool mAutoTransform;

	public bool IsMoving => mMoving;

	public GameObject Owner => ((Component)mTransform).gameObject;

	public Vector2 MovingDirection
	{
		get
		{
			//IL_0001: Unknown result type (might be due to invalid IL or missing references)
			return mLastMovingDir;
		}
	}

	public GroundType StandingGroundType
	{
		get
		{
			if ((mLastGridMask & 8) != 0)
			{
				return GroundType.Water;
			}
			if ((mLastGridMask & 0x40) != 0)
			{
				return GroundType.Shallow;
			}
			if ((mLastGridMask & 1) != 0)
			{
				return GroundType.None;
			}
			return GroundType.IgnoreKey;
		}
	}

	private MovementSensor()
	{
	}

	public MovementSensor(Transform transform, IMapMovementContainer myContainerHandler, bool autoTransform = false)
	{
		//IL_0020: Unknown result type (might be due to invalid IL or missing references)
		//IL_0025: Unknown result type (might be due to invalid IL or missing references)
		//IL_002b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0030: Unknown result type (might be due to invalid IL or missing references)
		mTransform = transform;
		mMyContainerHandler = myContainerHandler;
		mLastPos = Vector2.zero;
		mLastMovingDir = Vector2.zero;
		mLastGridMask = -1;
		mUpdateTick = 0f;
		mAutoTransform = autoTransform;
	}

	public void Update()
	{
		//IL_005c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0061: Unknown result type (might be due to invalid IL or missing references)
		//IL_0044: Unknown result type (might be due to invalid IL or missing references)
		//IL_0066: Unknown result type (might be due to invalid IL or missing references)
		//IL_006b: Unknown result type (might be due to invalid IL or missing references)
		//IL_006d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0072: Unknown result type (might be due to invalid IL or missing references)
		//IL_0082: Unknown result type (might be due to invalid IL or missing references)
		//IL_0087: Unknown result type (might be due to invalid IL or missing references)
		//IL_0091: Unknown result type (might be due to invalid IL or missing references)
		//IL_0096: Unknown result type (might be due to invalid IL or missing references)
		//IL_009a: Unknown result type (might be due to invalid IL or missing references)
		//IL_009b: Unknown result type (might be due to invalid IL or missing references)
		//IL_00ad: Unknown result type (might be due to invalid IL or missing references)
		//IL_00ae: Unknown result type (might be due to invalid IL or missing references)
		//IL_00af: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b4: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b7: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b8: Unknown result type (might be due to invalid IL or missing references)
		//IL_00c6: Unknown result type (might be due to invalid IL or missing references)
		//IL_00c8: Unknown result type (might be due to invalid IL or missing references)
		//IL_00fb: Unknown result type (might be due to invalid IL or missing references)
		//IL_00fc: Unknown result type (might be due to invalid IL or missing references)
		//IL_00fd: Unknown result type (might be due to invalid IL or missing references)
		//IL_0102: Unknown result type (might be due to invalid IL or missing references)
		//IL_013a: Unknown result type (might be due to invalid IL or missing references)
		//IL_013c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0148: Unknown result type (might be due to invalid IL or missing references)
		//IL_014a: Unknown result type (might be due to invalid IL or missing references)
		//IL_015e: Unknown result type (might be due to invalid IL or missing references)
		float time = Time.time;
		if (mUpdateTick > time)
		{
			return;
		}
		mUpdateTick = time + 0.05f;
		if (mMyContainerHandler == null)
		{
			return;
		}
		IMapMovementGround gridGround = mMyContainerHandler.GridGround;
		if (gridGround == null)
		{
			return;
		}
		Vector2 val = (Vector2)(mAutoTransform ? mMyContainerHandler.MyContainer.ToLocalPos(mTransform.position) : mTransform.localPosition);
		if (mLastPos == val)
		{
			StopMoving();
			return;
		}
		Vector2 val2 = mLastPos;
		int num = mLastGridMask;
		Vector2 val3 = mLastMovingDir;
		int gridMask = gridGround.GetGridMask(gridGround.PosToGrid((Vector3)val));
		Vector2 direction = GetDirection(val2, val);
		mLastPos = val;
		mLastGridMask = gridMask;
		mLastMovingDir = direction;
		if (num < 0 || IsInWater(num) != IsInWater(gridMask))
		{
			mOnStandingGroundChanged?.Invoke(StandingGroundType);
		}
		Vector2 val4 = val - val2;
		if (val4.sqrMagnitude >= mGridSqrMagnitude)
		{
			StopMoving();
			return;
		}
		if (!mMoving)
		{
			mMoving = true;
			mOnStartMoving?.Invoke();
		}
		if (val3 != Vector2.zero && val3 != direction)
		{
			mOnMovingDirectionChanged?.Invoke(direction);
		}
	}

	private void StopMoving()
	{
		//IL_0011: Unknown result type (might be due to invalid IL or missing references)
		//IL_0016: Unknown result type (might be due to invalid IL or missing references)
		if (mMoving)
		{
			mMoving = false;
			mLastMovingDir = Vector2.zero;
			mOnStopMoving?.Invoke();
		}
	}

	private bool IsInWater(int mask)
	{
		if ((mask & 8) != 0)
		{
			return true;
		}
		if ((mask & 0x40) != 0)
		{
			return true;
		}
		return false;
	}

	private Vector2 GetDirection(Vector2 start, Vector2 end)
	{
		//IL_0000: Unknown result type (might be due to invalid IL or missing references)
		//IL_0001: Unknown result type (might be due to invalid IL or missing references)
		//IL_0002: Unknown result type (might be due to invalid IL or missing references)
		//IL_0007: Unknown result type (might be due to invalid IL or missing references)
		//IL_0008: Unknown result type (might be due to invalid IL or missing references)
		//IL_0014: Unknown result type (might be due to invalid IL or missing references)
		//IL_0024: Unknown result type (might be due to invalid IL or missing references)
		//IL_0047: Unknown result type (might be due to invalid IL or missing references)
		//IL_002e: Unknown result type (might be due to invalid IL or missing references)
		//IL_005a: Unknown result type (might be due to invalid IL or missing references)
		//IL_0054: Unknown result type (might be due to invalid IL or missing references)
		//IL_0041: Unknown result type (might be due to invalid IL or missing references)
		//IL_003b: Unknown result type (might be due to invalid IL or missing references)
		Vector2 val = end - start;
		float num = Mathf.Abs(val.x);
		float num2 = Mathf.Abs(val.y);
		if (num == num2)
		{
			return Vector2.one;
		}
		if (num > num2)
		{
			if (val.x > 0f)
			{
				return Vector2.right;
			}
			return Vector2.left;
		}
		if (val.y > 0f)
		{
			return Vector2.up;
		}
		return Vector2.down;
	}

	public void BindStartMoving(Action callback)
	{
		mOnStartMoving = callback;
	}

	public void BindStopMoving(Action callback)
	{
		mOnStopMoving = callback;
	}

	public void BindStandingGroundChanged(Action<GroundType> callback)
	{
		mOnStandingGroundChanged = callback;
	}

	public void BindMovingDirectionChanged(Action<Vector2> callback)
	{
		mOnMovingDirectionChanged = callback;
	}
}

}
