using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MapUniformFloat
{

public class ECCharacterUniformFloatMovementTargetView : ECViewBase
{
	private const float kInterpolateValue = 0.3f;

	[SerializeField]
	private List<Transform> mFollowMoveSlots;

	private long mPlayerId;

	private IUniformFloatEntity mEnt;

	private Dictionary<Transform, Vector3> mTransAndDefaultLocalPosDict = new Dictionary<Transform, Vector3>();

	private ProfessionResourceOperationBag mDisposableBag = new ProfessionResourceOperationBag();

	private IUniformFloatPet mMapPet;

	public IMapPetManager MapPetManager { get; set; }

	public IUniformFloatPetUpdates MapPetManagerPetUpdateSubscriber { get; set; }

	public bool EntityEnted => mEnt?.Ended ?? true;

	protected override void Load()
	{
		base.Load();
		foreach (Transform mFollowMoveSlot in mFollowMoveSlots)
		{
			mTransAndDefaultLocalPosDict.Add(mFollowMoveSlot, mFollowMoveSlot.localPosition);
		}
		UniformFloatCharacterData component = GetComponent<UniformFloatCharacterData>();
		if (component != null)
		{
			mEnt = component.Entity;
			mPlayerId = component.PlayerId;
			DoOnPetUpdate();
			mDisposableBag = new ProfessionResourceOperationBag();
			mDisposableBag.Add(MapPetManagerPetUpdateSubscriber.Subscribe(OnMapPetManagerPetUpdate));
		}
	}

	protected override void Unload()
	{
		mEnt = null;
		mDisposableBag.Dispose();
		Transform val = default;
		Vector3 val2 = default;
		foreach (KeyValuePair<Transform, Vector3> item in mTransAndDefaultLocalPosDict)
		{
			val = item.Key; val2 = item.Value;
			Transform val3 = val;
			Vector3 localPosition = val2;
			val3.localPosition = localPosition;
		}
		mTransAndDefaultLocalPosDict.Clear();
		base.Unload();
	}

	public void FollowMove(Vector3 offset)
	{
		if (mFollowMoveSlots.Count <= 0)
		{
			return;
		}
		Transform val = default;
		Vector3 val2 = default;
		foreach (KeyValuePair<Transform, Vector3> item in mTransAndDefaultLocalPosDict)
		{
			val = item.Key; val2 = item.Value;
			Transform val3 = val;
			Vector3 val4 = val2;
			val3.localPosition = Vector3.Lerp(val3.localPosition, val4 + offset, 0.3f);
		}
	}

	public void StopFollow()
	{
		if (mFollowMoveSlots.Count <= 0)
		{
			return;
		}
		Transform val = default;
		Vector3 val2 = default;
		foreach (KeyValuePair<Transform, Vector3> item in mTransAndDefaultLocalPosDict)
		{
			val = item.Key; val2 = item.Value;
			Transform val3 = val;
			Vector3 localPosition = val2;
			val3.localPosition = localPosition;
		}
	}

	private void OnMapPetManagerPetUpdate(MapPetManagerPetUpdateInfo info)
	{
		if (info.PlayerId == mPlayerId)
		{
			DoOnPetUpdate();
		}
	}

	private void DoOnPetUpdate()
	{
		IUniformFloatPet mapPet = GetMapPet();
		if (!(mMapPet?.Owner == mapPet?.Owner))
		{
			Vector3 localPosition = default;
			if (mMapPet?.Owner != (Object)null && mTransAndDefaultLocalPosDict.Remove(mMapPet.PetSlot, out localPosition))
			{
				mMapPet.PetSlot.localPosition = localPosition;
			}
			mMapPet = mapPet;
			if (mMapPet?.Owner != (Object)null)
			{
				mTransAndDefaultLocalPosDict.Add(mMapPet.PetSlot, mMapPet.PetSlot.localPosition);
			}
		}
	}

	private IUniformFloatPet GetMapPet()
	{
		if (!MapPetManager.TryGetPet(mPlayerId, out var mapPet) || (Object)(object)mapPet.PetSlot == (Object)null)
		{
			return null;
		}
		return mapPet;
	}
}
}
