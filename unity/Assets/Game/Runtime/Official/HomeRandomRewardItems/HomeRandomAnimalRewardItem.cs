// Selected original native pickup item; see its source receipt.
using System;
using System.Collections.Generic;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;
using Cysharp.Threading.Tasks;
using Spine;
using Spine.Unity;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeUI;
using Object=UnityEngine.Object;
using Random=UnityEngine.Random;
namespace Zjcs.Official.HomeRandomRewardItems
{
public class HomeRandomAnimalRewardItem : HomeRandomRewardItem
{
	[SerializeField]
	private string mDisappear;
	[SerializeField]
	private string mAppear;
	[SerializeField]
	private string mLoop;

	[SerializeField]
	private SkeletonAnimation mAnimation;

	[SerializeField]
	private Zjcs.Official.ProfessionUI.MonoDictionary<int, string> mWeatherSkinDict;

	private IDisposable mEnvironmentSubscription;

	private void OnEnable()
	{
		mEnvironmentSubscription = Services.SubscribeEnvironmentSkinChanged(OnEnvironmentSkinChanged);
	}

	private void OnDisable()
	{
		mEnvironmentSubscription?.Dispose();
        mEnvironmentSubscription = null;
	}

	private void OnEnvironmentSkinChanged(HomeEnvironmentType environmentType, int skinId)
	{
		if (environmentType == HomeEnvironmentType.Weather)
		{
			SetSkin(skinId);
		}
	}

	protected override void Appear(bool immediately)
	{
		base.Appear(immediately);
		SetSkin(Services.PlayerData.GetEnvironmentSkinId(HomeEnvironmentType.Weather));
		if (immediately)
		{
			HomeWeaponAnimation.PlayAnimation(Services.AnimationBindings,mAnimation, mLoop, loop: true);
			TrackEntry current = mAnimation.AnimationState.GetCurrent(0);
			if (current != null)
			{
				current.TrackTime += Random.Range(0f, current.Animation.Duration);
			}
		}
		else
		{
			UniTaskExtensions.Forget(PlayEnterAnim());
		}
	}

	public override void Disappear()
	{
		UniTaskExtensions.Forget(OnGetHomeRandomReward());
	}

	private void SetSkin(int weatherSkinId)
	{
		if (mWeatherSkinDict.TryGetValue(weatherSkinId, out var value))
		{
			((SkeletonRenderer)mAnimation).Skeleton.SetSkin(value);
		}
	}

	protected override void SetOrder(int order)
	{
		((Renderer)((Component)mAnimation).GetComponent<MeshRenderer>()).sortingOrder = order;
	}

	private async UniTask OnGetHomeRandomReward()
	{
		HomeWeaponAnimation.PlayAnimation(Services.AnimationBindings, mAnimation, mDisappear, loop: false);
		await UniTask.WaitForSeconds(mAnimation.AnimationState.GetCurrent(0).Animation.Duration, false, (PlayerLoopTiming)8, default(CancellationToken), false);
		Object.Destroy(gameObject);
	}

	private async UniTask PlayEnterAnim()
	{
		HomeWeaponAnimation.PlayAnimation(Services.AnimationBindings, mAnimation, mAppear, loop: false);
		await UniTask.WaitForSeconds(mAnimation.AnimationState.GetCurrent(0).Animation.Duration, false, (PlayerLoopTiming)8, default(CancellationToken), false);
		HomeWeaponAnimation.PlayAnimation(Services.AnimationBindings, mAnimation, mLoop, loop: true);
	}
}
}
