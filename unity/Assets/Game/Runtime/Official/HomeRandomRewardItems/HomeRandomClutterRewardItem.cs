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
public class HomeRandomClutterRewardItem : HomeRandomRewardItem
{
	[SerializeField]
	private Transform mViewSlot;

	[SerializeField]
	private int mIndex;

	private IDisposable mDisposable;

	private List<IDisposable> mDisposableBag;

	private GameObject mGo;

	private int mSkinId;

	private int mWeatherId;

	private void OnEnable()
	{
		UpdateView();
		mDisposableBag = new List<IDisposable>();
		mDisposableBag.Add(Services.SubscribeFurnitureSkinChanged(OnFurnitureSkinChanged));
		mDisposableBag.Add(Services.SubscribeEnvironmentSkinChanged(OnEnvironmentSkinChanged));
	}

	private void OnDisable()
	{
		if (mDisposableBag != null)
        {
            foreach (var subscription in mDisposableBag) subscription?.Dispose();
            mDisposableBag.Clear();
        }
	}

	private void OnFurnitureSkinChanged(EFurniture furniture, int skinId)
	{
		if (furniture == EFurniture.FruitTree)
		{
			UpdateView();
		}
	}

	private void OnEnvironmentSkinChanged(HomeEnvironmentType environmentType, int skinId)
	{
		if (environmentType == HomeEnvironmentType.Weather)
		{
			UpdateView();
		}
	}

	private void UpdateView()
	{
		int furnitureSkinId = Services.PlayerData.GetFurnitureSkinId(EFurniture.FruitTree);
		int environmentSkinId = Services.PlayerData.GetEnvironmentSkinId(HomeEnvironmentType.Weather);
		if (mSkinId == furnitureSkinId && mWeatherId == environmentSkinId)
		{
			return;
		}
		mSkinId = furnitureSkinId;
		mWeatherId = environmentSkinId;
		AssetGuidProxy<GameObject> leavePrefab = Services.SkinConfiguration.GetLeavePrefab(furnitureSkinId, environmentSkinId, mIndex);
		if (leavePrefab != null)
		{
			Zjcs.Official.ProfessionUI.IProfessionAssetOperation<GameObject> assetOperationHandle = Services.Resources.LoadAssetByGuid<GameObject>(leavePrefab.AssetGuid);
			if ((Object)(object)mGo != (Object)null)
			{
				Object.Destroy((Object)(object)mGo);
			}
			mGo = Services.Instantiate(assetOperationHandle.Result, mViewSlot, false);
			mDisposable?.Dispose();
			mDisposable = assetOperationHandle;
			if (mSlot != null)
			{
				SetOrder(mSlot.SortingOrder);
			}
		}
	}

	public override void Disappear()
	{
		base.Disappear();
		Object.Destroy((Object)(object)((Component)this).gameObject);
	}

	protected override void SetOrder(int order)
	{
		if (!((Object)(object)mGo != (Object)null))
		{
			return;
		}
		SortingGroup val = default;
		if (mGo.TryGetComponent<SortingGroup>(out val))
		{
			val.sortingOrder = order;
			return;
		}
		SpriteRenderer componentInChildren = mGo.GetComponentInChildren<SpriteRenderer>();
		if ((Object)(object)componentInChildren != (Object)null)
		{
			((Renderer)componentInChildren).sortingOrder = order;
		}
	}
}
}
