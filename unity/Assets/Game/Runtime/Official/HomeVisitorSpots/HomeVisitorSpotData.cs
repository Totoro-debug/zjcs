// Selected official visitor road/stand-point control; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;
using Zjcs.Official.HomeActorSchedule;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorSpots
{
public class HomeVisitorSpotData : MonoBehaviour
{
	[SerializeField]
	private string mAnimParam;

	[SerializeField]
	private float mStayTime = 20f;

	[SerializeField]
	private bool mNeedTransition;

	[SerializeField]
	private float mTransitionDuration;

	[SerializeField]
	private float mTransitionXOffset;

	[SerializeField]
	private bool mOverrideSortingOrder;

	[SerializeField]
	private int mSortingOrder;

	private Vector3 mPos;

	private Vector3 mPosWithOffset;

	public string AnimParam => mAnimParam;

	public Vector3 TargetPos
	{
		get
		{
			return mPos;
		}
	}

	public float StayTime => mStayTime;

	public bool NeedTransition => mNeedTransition;

	public float TransitionDuration => mTransitionDuration;

	public bool OverrideSortingOrder => mOverrideSortingOrder;

	public int SortingOrder => mSortingOrder;

	public bool IsOccupied { get; private set; }

	public Vector3 PosWithOffset
	{
		get
		{
			return mPosWithOffset;
		}
	}

	public void Init()
	{
		mPos = ((Component)this).transform.localPosition;
		mPosWithOffset = mPos;
		if (mNeedTransition)
		{
			mPosWithOffset += new Vector3(mTransitionXOffset, 0f, 0f);
		}
	}

	public void SetOccupied(bool isOccupied)
	{
		IsOccupied = isOccupied;
	}
}
}
