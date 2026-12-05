// Complete selected current source; see current entity-radar-view receipt.
namespace Zjcs.Official.EntityRadar
{
using System;
using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer=Zjcs.Official.EntityContainers.MyContainer;
using IEventReceiver=Zjcs.Official.World.Map13EntityEvents.IEventReceiver;

[System.Serializable]
public class ECMapControllerEntityRadarView : ECViewBase, IMyContainerAddEntityEventReceiver, IEventReceiver, IMyContainerRemoveEntityEventReceiver, IGridTransformPosUpdatedEventReceiver
{
	private int mRadarCheckDis = 1;

	private readonly List<Pos2d> mAroundPosOffsetList = new List<Pos2d>();

	private HashSet<EcEntityIdentifier> mRangeEntityIdList = new HashSet<EcEntityIdentifier>();

	private HashSet<EcEntityIdentifier> mPreRangeEntityIdList = new HashSet<EcEntityIdentifier>();

	private MyEntity mMyEntity;

	private MyContainer mMapContainer;

	private ECGridTransformData mGridTransformComponent;

	private bool mInited;

	private bool mRegistered;

	private Action<ECWorldStageStateData, int, object> mOnStageStateUpdate;

	private Action<MapControllerEntityRadarTipBase> mOnTipHiden;

	protected readonly Dictionary<MyEntity, MapControllerEntityRadarTipBase> mRadarTipDict = new Dictionary<MyEntity, MapControllerEntityRadarTipBase>();

	public IWorldInputRootLookup MapRootManagerProxy { get; set; }

	public IRadarCharacterManager MapMyCharacterManager { get; set; }

	public IRadarWorldQueries MapInput { get; set; }

	protected override void Load()
	{
		base.Load();
		mMyEntity = mOwner.GetComponentInParent<MyEntity>(true);
		mOnStageStateUpdate = OnStageStateUpdate;
		mOnTipHiden = OnTipHiden;
		MapMyCharacterManager.OnMeMapControllerUpdated += new Action<IRadarCharacterController, IRadarCharacterController>(OnMeMapControllerUpdated);
		RefreshMeState();
	}

	protected override void Unload()
	{
		Unregister();
		MapMyCharacterManager.OnMeMapControllerUpdated -= new Action<IRadarCharacterController, IRadarCharacterController>(OnMeMapControllerUpdated);
		mMyEntity = null;
		mOnStageStateUpdate = null;
		mOnTipHiden = null;
		base.Unload();
	}

	private void OnMeMapControllerUpdated(IRadarCharacterController preController, IRadarCharacterController curController)
	{
		RefreshMeState();
	}

	private void RefreshMeState()
	{
		if (IsMe())
		{
			Register();
		}
		else
		{
			Unregister();
		}
	}

	private bool IsMe()
	{
		if ((Object)(object)mMyEntity == (Object)null)
		{
			return false;
		}
		IRadarCharacterController myMeUiCharacter = MapMyCharacterManager.MyMeUiCharacter;
		if (myMeUiCharacter == null)
		{
			return false;
		}
		MyEntity myEntity = myMeUiCharacter.MyEntity;
		if ((Object)(object)myEntity != (Object)null)
		{
			return myEntity.Id == mMyEntity.Id;
		}
		return false;
	}

	private void Register()
	{
		if (mRegistered)
		{
			return;
		}
		if (!mInited)
		{
			Init();
		}
		mMapContainer = (MyContainer)mMyEntity.myContainer;
		if ((Object)(object)mMapContainer == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return;
		}
		mGridTransformComponent = GetComponent<ECGridTransformData>();
		if (mGridTransformComponent == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			mMapContainer.EntityAddEvent += (IMyContainerAddEntityEventReceiver)this;
			mMapContainer.EntityRemoveEvent += (IMyContainerRemoveEntityEventReceiver)this;
			mGridTransformComponent.AddPosUpdatedReceiver(this);
			mRegistered = true;
			RefreshRadar();
		}
	}

	private void Unregister()
	{
		if (!mRegistered)
		{
			return;
		}
		mRegistered = false;
		if (mGridTransformComponent != null)
		{
			mGridTransformComponent.RemovePosUpdatedReceiver(this);
		}
		if ((Object)(object)mMapContainer != (Object)null)
		{
			mMapContainer.EntityAddEvent -= (IMyContainerAddEntityEventReceiver)this;
			mMapContainer.EntityRemoveEvent -= (IMyContainerRemoveEntityEventReceiver)this;
		}
		if (mRadarTipDict.Count > 0)
		{
			List<MapControllerEntityRadarTipBase> list = new List<MapControllerEntityRadarTipBase>(mRadarTipDict.Values);
			mRadarTipDict.Clear();
			foreach (MapControllerEntityRadarTipBase item in list)
			{
				item.Hide(immidietaly: true, mOnTipHiden);
			}
		}
		mRangeEntityIdList.Clear();
		mPreRangeEntityIdList.Clear();
	}

	private void Init()
	{
		mRadarCheckDis = MapInput.MapStageCostShowDistance;
		for (int i = -mRadarCheckDis; i <= mRadarCheckDis; i++)
		{
			for (int j = -mRadarCheckDis; j <= mRadarCheckDis; j++)
			{
				Pos2d item = new Pos2d(i, j);
				int num = item.Magnitude();
				if (num != 0 && num <= mRadarCheckDis)
				{
					mAroundPosOffsetList.Add(item);
				}
			}
		}
		mInited = true;
	}

	private void EntityEnter(EcEntityIdentifier entityId)
	{
		IMapControllerEntityRadarSupport radarSupport = GetRadarSupport(entityId);
		radarSupport?.RadarTipProvider.EntityEnter(this, radarSupport);
	}

	private void EntityLeave(EcEntityIdentifier entityId)
	{
		IMapControllerEntityRadarSupport radarSupport = GetRadarSupport(entityId);
		radarSupport?.RadarTipProvider.EntityLeave(this, radarSupport);
	}

	void IGridTransformPosUpdatedEventReceiver.GridTransform_OnPosUpdated(ECGridTransformData transform, Pos2d prePos)
	{
		RefreshRadar();
	}

	void IMyContainerAddEntityEventReceiver.MyContainer_OnEntityAdd(MyEntity entity)
	{
		if (((Object)(object)entity.myGridTransform != (Object)null) && Pos2d.Distance(mMyEntity.myGridTransform.Pos, entity.myGridTransform.Pos) <= mRadarCheckDis)
		{
			mPreRangeEntityIdList.Add(entity.Id);
			EntityEnter(entity.Id);
		}
	}

	void IMyContainerRemoveEntityEventReceiver.MyContainer_OnEntityRemove(MyEntity myEntity)
	{
		EcEntityIdentifier id = myEntity.Id;
		if (mPreRangeEntityIdList.Remove(id))
		{
			EntityLeave(id);
		}
	}

	private void RefreshRadar()
	{
		mRangeEntityIdList.Clear();
		foreach (Pos2d mAroundPosOffset in mAroundPosOffsetList)
		{
			Pos2d pos = mGridTransformComponent.Pos + mAroundPosOffset;
			IRadarGamePosData gamePosData = MapInput.FindGamePosData(pos);
			if (gamePosData == null || !gamePosData.ExistEntitys())
			{
				continue;
			}
			foreach (ECViewEntityData entity in gamePosData.Entitys)
			{
				mRangeEntityIdList.Add(entity.Id);
			}
		}
		foreach (EcEntityIdentifier mPreRangeEntityId in mPreRangeEntityIdList)
		{
			if (!mRangeEntityIdList.Contains(mPreRangeEntityId))
			{
				EntityLeave(mPreRangeEntityId);
			}
		}
		foreach (EcEntityIdentifier mRangeEntityId in mRangeEntityIdList)
		{
			if (!mPreRangeEntityIdList.Contains(mRangeEntityId))
			{
				EntityEnter(mRangeEntityId);
			}
		}
		HashSet<EcEntityIdentifier> hashSet = mRangeEntityIdList;
		HashSet<EcEntityIdentifier> hashSet2 = mPreRangeEntityIdList;
		mPreRangeEntityIdList = hashSet;
		mRangeEntityIdList = hashSet2;
	}

	public virtual MapControllerEntityRadarTipBase AddTip(IMapControllerEntityRadarSupport support, MapControllerEntityRadarTipBase prefab)
	{
		if (mRadarTipDict.TryGetValue(support.MyEntity, out var value))
		{
			InitTip(value, support);
			return value;
		}
		if (!prefab.CanShowTip(support.MyEntity))
		{
			return null;
		}
		value = MapControllerEntityRadarTipManager.Instance.GetTip(support.RadarEffectSlot, prefab);
		if ((Object)(object)value == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return null;
		}
		InitTip(value, support);
		ECWorldStageView eCWorldStageView = GetECWorldStageView(value.MyEntity);
		if (eCWorldStageView != null)
		{
			eCWorldStageView.OnStateUpdate += mOnStageStateUpdate;
		}
		mRadarTipDict.Add(value.MyEntity, value);
		return value;
	}

	private void OnStageStateUpdate(ECWorldStageStateData stageComp, int preState, object param)
	{
		if (((IWorldStageOperationState)stageComp).IsActive() && MapRootManagerProxy.TryGetEntity(((Zjcs.Official.LegacyWorldStages.LegacyWorldStageComponentData)stageComp).Entity.Id, out var myEnt) && mRadarTipDict.TryGetValue(myEnt, out var value))
		{
			RemoveTip(value.MyEntity);
		}
	}

	public virtual void RemoveTip(MyEntity entity, bool immidietaly = false)
	{
		if (!((Object)(object)entity == (Object)null) && mRadarTipDict.ContainsKey(entity) && mRadarTipDict.TryGetValue(entity, out var value))
		{
			value.Hide(immidietaly, mOnTipHiden);
		}
	}

	private void OnTipHiden(MapControllerEntityRadarTipBase tip)
	{
		MyEntity myEntity = tip.MyEntity;
		ECWorldStageView eCWorldStageView = GetECWorldStageView(myEntity);
		if (eCWorldStageView != null)
		{
			eCWorldStageView.OnStateUpdate -= mOnStageStateUpdate;
		}
		mRadarTipDict.Remove(myEntity);
		MapControllerEntityRadarTipManager.Instance.RecycleTip(tip);
	}

	private void InitTip(MapControllerEntityRadarTipBase tip, IMapControllerEntityRadarSupport support)
	{
		tip.Init(support.MyEntity);
		tip.Show();
	}

	private ECWorldStageView GetECWorldStageView(MyEntity myEntity)
	{
		if ((Object)(object)myEntity == (Object)null)
		{
			return null;
		}
		ECWorldStageView eCView = myEntity.GetECView<ECWorldStageView>();
		if (eCView == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return null;
		}
		return eCView;
	}

	private IMapControllerEntityRadarSupport GetRadarSupport(EcEntityIdentifier entityId)
	{
		if ((Object)(object)mMapContainer == (Object)null)
		{
			return null;
		}
		MyEntity entity = mMapContainer.GetEntity(entityId);
		if ((Object)(object)entity == (Object)null)
		{
			return null;
		}
		return MapControllerEntityRadarSupportUtils.GetMapControllerEntityRadarSupport(entity);
	}
}

}
