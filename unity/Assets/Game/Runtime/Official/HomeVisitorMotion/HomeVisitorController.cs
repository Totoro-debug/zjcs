// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public class HomeVisitorController : IStateContext
{
	private IHomeVisitorMotionView mView;

	private HomeVisitorSpotManager mSpotManager;

	private HomeVisitorSpotData mSpotData;

	private HomeVisitorState mVisitorState;

	private HomeVisitorState mPreviousState;

	private float mTargetPosPercent;

	private float mTime;

	private Action mDisappearCompleteCallback;

	private Dictionary<HomeVisitorState, IStateBehavior> mStateBehaviorDict = new Dictionary<HomeVisitorState, IStateBehavior>
	{
		{
			HomeVisitorState.TeleportAppear,
			new TeleportAppearStateBehavior()
		},
		{
			HomeVisitorState.TeleportDisappear,
			new TeleportDisappearStateBehavior()
		},
		{
			HomeVisitorState.ThinkMove,
			new StartStateBehavior()
		},
		{
			HomeVisitorState.FreeMove,
			new FreeMoveStateBehavior()
		},
		{
			HomeVisitorState.GoToSpot,
			new GoToSpotStateBehavior()
		},
		{
			HomeVisitorState.EnterSpot,
			new EnterSpotStateBehavior()
		},
		{
			HomeVisitorState.Wait,
			new WaitStateBehavior()
		},
		{
			HomeVisitorState.ExitSpot,
			new ExitSpotStateBehavior()
		}
	};

	public IHomeVisitorMotionView View => mView;

	public HomeVisitorSpotManager SpotManager => mSpotManager;

	public HomeVisitorSpotData SpotData => mSpotData;

	public void Init(IHomeVisitorMotionView homeVisitorView, HomeVisitorSpotManager spotManager, bool immediately, Action<HomeVisitorController> onInit)
	{
		mView = homeVisitorView;
		mSpotManager = spotManager;
		homeVisitorView.CallWhenLoadComplete(() =>
		{
			onInit?.Invoke(this);
			ChangeState((!immediately) ? HomeVisitorState.TeleportAppear : HomeVisitorState.ThinkMove);
			Update(0f);
		});
	}

	public void MoveSpotImmediately()
	{
		if ((Object)(object)mSpotData == (Object)null && mSpotManager.TryOccupySpot(out var spotData))
		{
			mSpotData = spotData;
		}
		if ((Object)(object)mSpotData != (Object)null)
		{
			mView.SetPos(mSpotData.TargetPos);
			if (mSpotData.OverrideSortingOrder)
			{
				mView.SetSortingOrder(mSpotData.SortingOrder);
			}
		}
	}

	public void SetCreatePos()
	{
		mView.SetPos(mSpotManager.CreatePos);
	}

	public void Update(float deltaTime)
	{
		if (mStateBehaviorDict.TryGetValue(mVisitorState, out var value))
		{
			value.OnUpdate(this, deltaTime);
		}
	}

	public void ChangeState(HomeVisitorState newState)
	{
		if (mVisitorState != newState)
		{
			if (mStateBehaviorDict.TryGetValue(mVisitorState, out var value))
			{
				value.OnExit(this);
			}
			mPreviousState = mVisitorState;
			mVisitorState = newState;
			if (mStateBehaviorDict.TryGetValue(mVisitorState, out var value2))
			{
				value2.OnEnter(this);
			}
		}
	}

	public void FreeSpot()
	{
		if ((Object)(object)mSpotData != (Object)null && (Object)(object)mSpotManager != (Object)null)
		{
			mSpotManager.FreeSpot(mSpotData);
			mSpotData = null;
		}
	}

	public void Disappear(Action onComplete)
	{
		mDisappearCompleteCallback = onComplete;
		ChangeState(HomeVisitorState.TeleportDisappear);
	}

	public void Clear()
	{
		if (mStateBehaviorDict.TryGetValue(mVisitorState, out var value))
		{
			value.OnExit(this);
		}
		FreeSpot();
		mTargetPosPercent = 0f;
		mView = null;
		mSpotManager = null;
		mTime = 0f;
		mVisitorState = HomeVisitorState.None;
		mPreviousState = HomeVisitorState.None;
		mDisappearCompleteCallback = null;
	}

	public void SetSpotData(HomeVisitorSpotData spotData)
	{
		mSpotData = spotData;
	}

	public float GetTargetPosPercent()
	{
		return mTargetPosPercent;
	}

	public void SetTargetPosPercent(float posPercent)
	{
		mTargetPosPercent = posPercent;
	}

	public float GetTime()
	{
		return mTime;
	}

	public void SetTime(float time)
	{
		mTime = time;
	}

	public HomeVisitorState GetCurrentState()
	{
		return mVisitorState;
	}

	public HomeVisitorState GetPreviousState()
	{
		return mPreviousState;
	}

	public void MarkDisappeared()
	{
		mDisappearCompleteCallback?.Invoke();
	}

	public bool MoveToTargetPosPercent(float percent, float deltaTime)
	{
		float roadPercent = mSpotManager.GetRoadPercent(mView.Pos.x);
		int num = ((percent > roadPercent) ? 1 : (-1));
		float num2 = (float)num * mView.MoveSpeed * deltaTime / mSpotManager.RoadDistance;
		float num3 = roadPercent + num2;
		int num4;
		Vector3 posByPercent;
		if (num <= 0 || !(num3 >= percent))
		{
			if (num < 0)
			{
				num4 = ((num3 <= percent) ? 1 : 0);
				if (num4 != 0)
				{
					goto IL_0070;
				}
			}
			else
			{
				num4 = 0;
			}
			posByPercent = mSpotManager.GetPosByPercent(num3);
			goto IL_007c;
		}
		num4 = 1;
		goto IL_0070;
		IL_0070:
		posByPercent = mSpotManager.GetPosByPercent(percent);
		goto IL_007c;
		IL_007c:
		Vector3 pos = posByPercent;
		mView.SetPos(pos);
		return (byte)num4 != 0;
	}

	public bool TransitionToTargetPos(Vector3 from, Vector3 to, float deltaTime, float duration)
	{
		mTime += deltaTime;
		if (mTime >= duration)
		{
			mView.SetPos(to);
			return true;
		}
		Vector3 pos = Vector3.Lerp(from, to, mTime / duration);
		mView.SetPos(pos);
		return false;
	}
}
}
