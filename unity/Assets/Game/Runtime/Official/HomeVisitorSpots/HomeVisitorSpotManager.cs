// Selected official visitor road/stand-point control; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;
using Zjcs.Official.HomeActorSchedule;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorSpots
{
[ExecuteInEditMode]
public class HomeVisitorSpotManager : MonoBehaviour
{
    public Func<int, int, int> RandomRange { get; set; }

	[SerializeField]
	private Vector3 mCreatePos;

	[SerializeField]
	private Vector3[] mRoadPoints;

	private float mRoadDistance;

	private List<HomeVisitorSpotData> mStandSpotList = new List<HomeVisitorSpotData>();

	private HomeVisitorSpotData mLastReturnSpotData;

	private AnimationCurve mPosXCurve = new AnimationCurve();

	private AnimationCurve mPosYCurve = new AnimationCurve();

	private AnimationCurve mPosZCurve = new AnimationCurve();

	private bool mInited;

	public Vector3 CreatePos
	{
		get
		{
			return mCreatePos;
		}
	}

	public float RoadDistance => mRoadDistance;

	private void Awake()
	{
		InitIfNeeded();
	}

	public void InitIfNeeded()
	{
		if (mInited)
		{
			return;
		}
		Vector3[] array = mRoadPoints;
		foreach (Vector3 val in array)
		{
			float roadPercent = GetRoadPercent(val.x);
			mPosXCurve.AddKey(roadPercent, val.x);
			mPosYCurve.AddKey(roadPercent, val.y);
			mPosZCurve.AddKey(roadPercent, val.z);
		}
		Vector3[] array2 = mRoadPoints;
		mRoadDistance = array2[array2.Length - 1].x - mRoadPoints[0].x;
		((Component)this).GetComponentsInChildren<HomeVisitorSpotData>(true, mStandSpotList);
		foreach (HomeVisitorSpotData mStandSpot in mStandSpotList)
		{
			mStandSpot.Init();
		}
		mInited = true;
	}

	public bool TryOccupySpot(out HomeVisitorSpotData spotData)
	{
		List<HomeVisitorSpotData> list = CollectionPool<List<HomeVisitorSpotData>, HomeVisitorSpotData>.Get();
		foreach (HomeVisitorSpotData mStandSpot in mStandSpotList)
		{
			if (!mStandSpot.IsOccupied)
			{
				list.Add(mStandSpot);
			}
		}
		list.Remove(mLastReturnSpotData);
		spotData = ((list.Count == 0) ? null : list[HomeScheduleRandom.Range(0, list.Count, RandomRange)]);
		CollectionPool<List<HomeVisitorSpotData>, HomeVisitorSpotData>.Release(list);
		if ((Object)(object)spotData == (Object)null)
		{
			return false;
		}
		spotData.SetOccupied(isOccupied: true);
		return true;
	}

	public void FreeSpot(HomeVisitorSpotData spotData)
	{
		spotData.SetOccupied(isOccupied: false);
		mLastReturnSpotData = spotData;
	}

	public Vector3 GetPosByPercent(float percent)
	{
		return new Vector3(GetPosXByPercent(percent), GetPosYByPercent(percent), GetPosZByPercent(percent));
	}

	public float GetPosXByPercent(float percent)
	{
		return mPosXCurve.Evaluate(percent);
	}

	public float GetPosYByPercent(float percent)
	{
		return mPosYCurve.Evaluate(percent);
	}

	public float GetPosZByPercent(float percent)
	{
		return mPosZCurve.Evaluate(percent);
	}

	public float GetRoadPercent(float x)
	{
		float x2 = mRoadPoints[0].x;
		Vector3[] array = mRoadPoints;
		float x3 = array[array.Length - 1].x;
		return Mathf.Clamp01((x - x2) / (x3 - x2));
	}

	public Vector3 GetRoadPosByPos(Vector3 pos)
	{
		float roadPercent = GetRoadPercent(pos.x);
		return GetPosByPercent(roadPercent);
	}

	public float GetRandomPosPercent()
	{
		return HomeScheduleRandom.Range(0f, 1f, RandomRange);
	}

	public HomeVisitorSpotManager()
	{
	}
}
}
