// Migrated complete selected official class; consumed state/services use explicit host boundaries.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using IMyEntityStartEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartEventReceiver;
using IMyEntityRemoveEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemoveEventReceiver;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityContainers;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.MapRootVisibility;
using Zjcs.Official.MapRootFog;
using Zjcs.Official.World.NativeTerrain.Common;
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Rendering.Universal;


namespace Zjcs.Official.MapRootViews
{
[Serializable]
public class CharacterRegionLightHandler
{
	private enum FadeToward
	{
		None,
		In,
		Out
	}

	[SerializeField]
	private Light2D mLight;

	[SerializeField]
	private float mDefautFadeTime;

	private bool mUnderControl;

	private IRootLightGrid mGridTransform;

	private MapRegionStatus mLastRegionStatus;

	private MyEntity mMyEntity;

	public IRootRegionLightContext Context { get; set; }

	private IRootRegionLightContext mMapRootMgr;

	private float mInitialIntensity;

	private FadeToward mFadeTowardStatus;

	private Coroutine mFadeCoroutine;

	private bool mInited;

	public void OnEntityStart(MyEntity myEnt)
	{
		if (!((Object)(object)mLight == (Object)null))
		{
			mMyEntity = myEnt;
			mInitialIntensity = mLight.intensity;
			mMapRootMgr = Context;
			mInited = true;
			if (Context.MainPlayer != null)
			{
				Context.MainPlayer.OnMapStatusUpdate += MainPlayer_OnMapStatusUpdate;
			}
			TryActivate();
		}
	}

	public void OnEntityRemove()
	{
		mInited = false;
		StopFade();
		if (Context.MainPlayer != null)
		{
			Context.MainPlayer.OnMapStatusUpdate -= MainPlayer_OnMapStatusUpdate;
		}
		if (mUnderControl)
		{
			Context.GetGrid(mMyEntity.Entity).PosUpdatedEvent -= GridTransform_OnPosUpdated;
			mUnderControl = false;
			mLastRegionStatus = MapRegionStatus.None;
			mFadeTowardStatus = FadeToward.None;
		}
	}

	private void TryActivate()
	{
		if (mUnderControl)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return;
		}
		mUnderControl = false;
		if (Context.GetPlayerId(mMyEntity.Entity) == Context.MainPlayer.Id)
		{
			mUnderControl = true;
			IRootLightGrid component = Context.GetGrid(mMyEntity.Entity);
			component.PosUpdatedEvent += GridTransform_OnPosUpdated;
			mGridTransform = component;
		}
		if (mUnderControl)
		{
			MapRegionStatus mapRegionStatus = GetMapRegionStatus(mGridTransform);
			bool flag = mapRegionStatus == MapRegionStatus.Private;
			TryFade(flag ? FadeToward.In : FadeToward.Out, 0f);
			mLastRegionStatus = mapRegionStatus;
		}
	}

	public void FadeOut(float durationTime)
	{
		if (!mInited)
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
			StopFade();
			TryFade(FadeToward.Out, 0f);
		}
		else
		{
			TryFade(FadeToward.Out, durationTime);
		}
	}

	public void FadeIn(float durationTime)
	{
		if (!mInited)
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
			StopFade();
			TryFade(FadeToward.In, 0f);
		}
		else
		{
			TryFade(FadeToward.In, durationTime);
		}
	}

	private void TryFade(FadeToward fadeToward, float durationTime)
	{
		if (mFadeTowardStatus != fadeToward)
		{
			StopFade();
			mFadeTowardStatus = fadeToward;
			if (durationTime == 0f)
			{
				((Component)mLight).gameObject.SetActive(fadeToward == FadeToward.In);
				mLight.intensity = ((fadeToward == FadeToward.In) ? mInitialIntensity : 0f);
			}
			else if (((Behaviour)mMyEntity).isActiveAndEnabled)
			{
				mFadeCoroutine = ((MonoBehaviour)mMyEntity).StartCoroutine(Fade(fadeToward, durationTime));
			}
		}
	}

	private void StopFade()
	{
		if (mFadeCoroutine != null)
		{
			((MonoBehaviour)mMyEntity).StopCoroutine(mFadeCoroutine);
			mFadeCoroutine = null;
		}
	}

	private void MainPlayer_OnMapStatusUpdate(int arg1, int arg2, MapRegionStatus arg3, MapRegionStatus arg4)
	{
		if (mUnderControl)
		{
			IRootLightGrid gridTransform = Context.GetGrid(mMyEntity.Entity);
			MapRegionStatus mapRegionStatus = GetMapRegionStatus(gridTransform);
			if (mapRegionStatus != mLastRegionStatus)
			{
				mLastRegionStatus = mapRegionStatus;
				ChangeForVisibility(mapRegionStatus);
			}
		}
	}

	public void GridTransform_OnPosUpdated(IRootLightGrid transform, Pos2d prePos)
	{
		if (mUnderControl)
		{
			MapRegionStatus mapRegionStatus = GetMapRegionStatus(transform);
			if (mapRegionStatus != mLastRegionStatus)
			{
				mLastRegionStatus = mapRegionStatus;
				ChangeForVisibility(mapRegionStatus);
			}
		}
	}

	private void ChangeForVisibility(MapRegionStatus status)
	{
		TryFade((status == MapRegionStatus.Private) ? FadeToward.In : FadeToward.Out, mDefautFadeTime);
	}

	private IEnumerator Fade(FadeToward toward, float durationTime)
	{
		float from;
		float to;
		float elpased;
		if (toward == FadeToward.In)
		{
			((Component)mLight).gameObject.SetActive(true);
			from = 0f;
			to = mInitialIntensity;
			elpased = mLight.intensity / to * durationTime;
		}
		else
		{
			from = mInitialIntensity;
			to = 0f;
			elpased = (from - mLight.intensity) / from * durationTime;
		}
		while (true)
		{
			elpased += Time.deltaTime;
			mLight.intensity = Mathf.Lerp(from, to, Mathf.Clamp01(elpased / durationTime));
			if (!(elpased < durationTime))
			{
				break;
			}
			yield return null;
		}
		if (toward == FadeToward.Out)
		{
			((Component)mLight).gameObject.SetActive(false);
		}
	}

	private MapRegionStatus GetMapRegionStatus(IRootLightGrid gridTrans)
	{
		if (gridTrans == null || !gridTrans.HasContainer)
		{
			return MapRegionStatus.None;
		}
		int classId = gridTrans.ContainerClassId;
		int num = mMapRootMgr.GridToRegion(classId, gridTrans.Pos);
		if (num < 0)
		{
			return MapRegionStatus.None;
		}
		return mMapRootMgr.GetMapStatusInTeam(classId, num);
	}
}

}
