// Complete selected official source; platform state and services are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using System;
using UnityEngine;

namespace Zjcs.Official.MapCharacterViews
{
[System.Serializable]
public abstract class ECMapCharacterBaseView : ECViewBase, IMyMapController
{
	[SerializeField]
	protected MyMapCharacterDataSupporter mData;

	protected MyMapCharacterGridOverlaySupporter mGridOverlaySupporter;

	protected MoveAgent mMoveAgent;

	protected GridMoverComponentData mGridMoverComponent;

	protected ActionAgentComponentData mActionAgentComponent;

	protected MyMapRegionStatus mMyMapRegionVisibility;

	protected MyMapCharacterStatusType mMyMapCharacterStatusType;

	protected MyMapMainCharacterAgent mMyMapMainCharacterAgent;

	protected IDirectionGuiderItemProvider mDirectionGuiderItemProvider;

	protected MapCharacterOverlayHandler mCharacterOverlayHandler = new MapCharacterOverlayHandler();

	protected Action mOnFadeCompletedAction;

	private MyEntity mMyEntity;

	private IMapCharacter mMapCharacter;

	protected override int mOrder => -1;

	public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager { get; set; }

	public IMapScreenPlayerOptimizer ScreenPlayerOptimizer { get; set; }

	public IMapMyCharacterManagerProxy MapMyCharacterManager { get; set; }

	public long PlayerId
	{
		get
		{
			if (!(TargetData == null))
			{
				return TargetData.TargetId;
			}
			return 0L;
		}
	}

	public virtual IProfessionInfoTarget TargetData => MapCharacter?.Character?.TargetData;

	public virtual IMapCharacter MapCharacter => mMapCharacter ?? (mMapCharacter = GetComponent<IMapCharacter>());

	public Vector3 WorldPos
	{
		get
		{
			if (!((Object)(object)mMyEntity != (Object)null))
			{
				return mOwner.transform.position;
			}
			return ((Component)mMyEntity).transform.position;
		}
	}

	public MoveAgent MoveAgent => mMoveAgent;

	public GameObject GameObject
	{
		get
		{
			if (!((Object)(object)mMyEntity != (Object)null))
			{
				return mOwner;
			}
			return ((Component)mMyEntity).gameObject;
		}
	}

	public Pos2d GridPos => MyGridTransform.Pos;

	public MyEntity MyEntity => mMyEntity;

	public GridMoverComponentData GridMover => mGridMoverComponent;

	public ActionAgentComponentData ActionAgentComponent => mActionAgentComponent;

	public MyGridTransform MyGridTransform
	{
		get
		{
			if (!((Object)(object)mMyEntity != (Object)null))
			{
				return null;
			}
			return mMyEntity.myGridTransform;
		}
	}

	public MyMapRegionStatus MyMapRegionStatus => mMyMapRegionVisibility;

	public MyMapCharacterStatusType MapCharacterStatusType => mMyMapCharacterStatusType;

	public IMapCharacterIcon MyIcon => mData.MyIcon;

	protected override void Load()
	{
		base.Load();
		mMyEntity = mOwner.GetComponentInParent<MyEntity>(true);
		mGridOverlaySupporter = new MyMapCharacterGridOverlaySupporter(mEntityFadeAnimationBridge);
		if (PlayerId == MapMyCharacterManager.Context.MainPlayerId)
		{
			mMyMapMainCharacterAgent = new MyMapMainCharacterAgent(this, MapMyCharacterManager);
			mDirectionGuiderItemProvider = new PlayerDirectionGuiderItemProvider(DirectionGuiderDisplayManager, this);
			DirectionGuiderDisplayManager.Add(mDirectionGuiderItemProvider);
		}
		mMyMapMainCharacterAgent?.OnIniting();
		try
		{
			mMoveAgent = mOwner.GetComponentInParent<MoveAgent>(true);
			mGridMoverComponent = mEntity.GetComponent<GridMoverComponentData>();
			mActionAgentComponent = mEntity.GetComponent<ActionAgentComponentData>();
			mMyMapRegionVisibility = mOwner.GetComponentInParent<MyMapRegionStatus>(true);
			if (TargetData != null)
			{
				mData.MyIcon.Init(TargetData, keepUpdate: false, forceShowStatus: true);
			}
		}
		catch (Exception exception)
		{
			UnityEngine.Debug.LogException(exception);
		}
		if ((bool)mData.PlayerAppearance)
		{
			try
			{
				mData.PlayerAppearance.Init(PlayerId);
			}
			catch (Exception exception2)
			{
				UnityEngine.Debug.LogException(exception2);
			}
		}
		mMyMapMainCharacterAgent?.OnInited();
		mMyMapMainCharacterAgent?.OnStart();
		MapMyCharacterManager.AddCharacter(PlayerId, this);
		mCharacterOverlayHandler.OnStart(MyGridTransform, ScreenPlayerOptimizer);
		mGridOverlaySupporter.FadeIn(mOnFadeCompletedAction);
	}

	protected override void Unload()
	{
		mData.MyIcon.ResetInitState();
		mMyMapMainCharacterAgent?.OnEnd();
		if ((bool)mData.PlayerAppearance)
		{
			mData.PlayerAppearance.Clear();
		}
		if (MapMyCharacterManager.TryGetCharacter(PlayerId, out var myMapController) && (Object)(object)myMapController.MyEntity != (Object)null && myMapController.MyEntity.ClassId == mEntity.ClassId)
		{
			MapMyCharacterManager.RemoveCharacter(PlayerId);
		}
		if (PlayerId == MapMyCharacterManager.Context.MainPlayerId)
		{
			DirectionGuiderDisplayManager.Remove(mDirectionGuiderItemProvider);
		}
		mDirectionGuiderItemProvider = null;
		mCharacterOverlayHandler.OnEnd();
		mGridOverlaySupporter.FadeOut();
		mMyMapMainCharacterAgent = null;
		mMapCharacter = null;
		mMyEntity = null;
		base.Unload();
	}

	public abstract MyMapCharacterStatusType GetStatusType();

	public abstract void TeamMemberPlayerStatusUpdate();

	public abstract void StartOnlyClientMove(MyMapCharacterStatusType type);

	public abstract void EndOnlyClientMove();

	public virtual void SetModelShowOrder(int order)
	{
		mGridOverlaySupporter.SetModelShowOrder(order);
	}
}
}
