using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.HomeCountControlsUI;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System.Collections.Generic;
using UnityEngine;

public class MapAutoInteractionHandler : IMapAutoInteractionHandler, System.IDisposable
{
	public IMapAutoInteractionWorld World { get; set; }
    public MapAutoInteractionHandlerConfig Config { get; set; }
    public System.Action<AutoInteractionStatesUpdatedEventData> StateUpdated { get; set; }
    private HashSet<int> mTargetEntityClassId;

	private int mArea = -1;

	private List<TrackingWorldEntity> mTargetEntities = new List<TrackingWorldEntity>();

	private bool mIsStart;

	private bool mIsMoving;

	private bool mIsTransfering;

	private bool mIsInteracting;

	private float mNextInteractionTime;

	private float mNextInteractionSaveTime;

	private ITrackingAutoPlayable mMyPlayable;

	private IAutoInteractionSupporter mAutonInteractionSupporter;

	private TrackingWorldEntity mClickTargetEntity;
	public TrackingWorldEntity CurrentTarget => mClickTargetEntity;

	

	bool IMapAutoInteractionHandler.IsStart => mIsStart;

	IAutoInteractionSupporter IMapAutoInteractionHandler.AutonInteractionSupporter => mAutonInteractionSupporter;

	void IMapAutoInteractionHandler.Start(IAutoInteractionSupporter autonInteractionSupporter)
	{
		if (mIsStart)
		{
			((IMapAutoInteractionHandler)this).Stop();
		}
		mIsStart = true;
		mAutonInteractionSupporter = autonInteractionSupporter;
		mTargetEntityClassId = autonInteractionSupporter.TargetEntityClassIds;
		if (mArea < 0)
		{
			FindPriorityArea();
		}
		InitTargetEntities();
		AddListener();
		mAutonInteractionSupporter.Init();
		StateUpdated?.Invoke(new AutoInteractionStatesUpdatedEventData(mIsStart));
		if ((Object)(object)Config.AutoInteractionPlayable != (Object)null)
		{
			mMyPlayable = World.Play(Config.AutoInteractionPlayable);
		}
	}

	void IMapAutoInteractionHandler.Stop()
	{
		if (mIsStart)
		{
			mAutonInteractionSupporter.Release();
			RemoveListener();
			Reset();
			StateUpdated?.Invoke(new AutoInteractionStatesUpdatedEventData(mIsStart));
			
			if (mMyPlayable != null)
			{
				mMyPlayable.Stop();
				mMyPlayable = null;
			}
		}
	}

	private void AddListener() { World.EntityStarted += OnEntityStarted;
        World.EntityRemoved += OnEntityRemoved;
        World.StageInteracted += OnStageInteractive;
        World.ManualMoveClick += OnClickSuccessForMove;
        World.ManualEntityClick += OnClickSuccessEntity;
        World.ActionStarted += OnActionStarted;
        World.ActionEnded += OnActionEnded; }

	private void RemoveListener() { World.EntityStarted -= OnEntityStarted;
        World.EntityRemoved -= OnEntityRemoved;
        World.StageInteracted -= OnStageInteractive;
        World.ManualMoveClick -= OnClickSuccessForMove;
        World.ManualEntityClick -= OnClickSuccessEntity;
        World.ActionStarted -= OnActionStarted;
        World.ActionEnded -= OnActionEnded; }

	private void Reset()
	{
		mTargetEntityClassId = null;
		mArea = -1;
		mNextInteractionTime = 0f;
		mClickTargetEntity = null;
		mTargetEntities.Clear();
		mIsMoving = false;
		mIsInteracting = false;
		mIsTransfering = false;
		mIsStart = false;
	}

	private void OnActionStarted(MapAutoActionType actionType, bool autoRouting)
    {
        switch (actionType)
        {
            case MapAutoActionType.Move: mIsMoving = true; return;
            case MapAutoActionType.Interaction:
            case MapAutoActionType.WorldBattleReadyShow: mIsInteracting = true; return;
        }
        if (actionType == MapAutoActionType.WorldTransfer)
        {
            if (autoRouting) mIsTransfering = true;
            else ((IMapAutoInteractionHandler)this).Stop();
        }
    }

	private void OnActionEnded(MapAutoActionType actionType)
	{
		switch (actionType)
		{
		case MapAutoActionType.Move:
			mIsMoving = false;
			UpdateNextSafeTime();
			break;
		case MapAutoActionType.Interaction:
		case MapAutoActionType.WorldBattleReadyShow:
			mIsInteracting = false;
			UpdateNextSafeTime();
			break;
		case MapAutoActionType.WorldTransfer:
			mIsTransfering = false;
			UpdateNextSafeTime();
			break;
		}
	}

	public void Update()
	{
		if (mIsStart && !mIsMoving && !mIsInteracting && !mIsTransfering)
		{
			if (Time.time >= mNextInteractionSaveTime)
			{
				InitTargetEntities();
				TryClickNextEntity();
			}
			else if (mClickTargetEntity == null && !(Time.time <= mNextInteractionTime))
			{
				TryClickNextEntity();
			}
		}
	}

	public void Dispose()
	{
		((IMapAutoInteractionHandler)this).Stop();
	}

	protected void InitTargetEntities()
	{
		if (mArea < 0)
		{
			return;
		}
		mTargetEntities.Clear();
		foreach (int item in mTargetEntityClassId)
		{
			if (!World.GetEntitiesByClassId(item, out var ecEntities))
			{
				continue;
			}
			foreach (TrackingWorldEntity value in ecEntities)
			{
				if (IsVaildEntity(value))
				{
					mTargetEntities.Add(value);
				}
			}
		}
	}

	private void FindPriorityArea()
	{
		TrackingWorldEntity ecEntity = null;
		int distance = int.MaxValue;
		int sourceArea = -1;
		Pos2d gridPos = World.PlayerGrid;
		foreach (int item in mTargetEntityClassId)
		{
			if (!World.GetEntitiesByClassId(item, out var ecEntities))
			{
				continue;
			}
			foreach (TrackingWorldEntity value in ecEntities)
			{
				if (IsVaildEntity(value) && IsBetterEntity(ecEntity, sourceArea, distance, value) && World.CanClick(value))
				{
					ecEntity = value;
					sourceArea = World.QueryArea(ecEntity.Grid);
					distance = Pos2d.Distance(ecEntity.Grid, gridPos);
				}
			}
		}
		mArea = sourceArea;
	}

	private bool IsBetterEntity(TrackingWorldEntity sourceEcEntity, int sourceArea, int distance, TrackingWorldEntity targetOtherEntity)
	{
		Pos2d gridPos = World.PlayerGrid;
		if (sourceEcEntity == null)
		{
			return true;
		}
		if (targetOtherEntity == null)
		{
			return false;
		}
		int num = World.QueryArea(targetOtherEntity.Grid);
		if (sourceArea != num)
		{
			if (sourceArea == mAutonInteractionSupporter.PriorityArea)
			{
				return false;
			}
			if (num == mAutonInteractionSupporter.PriorityArea)
			{
				return true;
			}
		}
		int num2 = Pos2d.Distance(targetOtherEntity.Grid, gridPos);
		return distance < num2;
	}

	private void OnClickSuccessForMove()
	{
		((IMapAutoInteractionHandler)this).Stop();
	}

	private void OnClickSuccessEntity(TrackingWorldEntity entity)
	{
		if ((mClickTargetEntity == null || mClickTargetEntity != entity) && !World.IsCharacter(entity))
		{
			((IMapAutoInteractionHandler)this).Stop();
		}
	}

	private void OnStageInteractive(TrackingWorldEntity stage)
    {
        mNextInteractionTime = Time.time + Config.IntervalTime;
        mNextInteractionTime += World.InteractionDuration(stage, mClickTargetEntity.ClassId);
        UpdateNextSafeTime();
        mAutonInteractionSupporter.TouchTimesSuccess();
    }

	private void TryClickNextEntity()
	{
		foreach (int item in mTargetEntityClassId)
		{
			if (World.FunctionDisabled(item))
			{
				World.Broadcast("AutoInteraction_Entity_FunctionDisable_Tip");
				((IMapAutoInteractionHandler)this).Stop();
				return;
			}
		}
		if (!World.HasPlayer || mAutonInteractionSupporter.CheckAutoStop())
		{
			((IMapAutoInteractionHandler)this).Stop();
		}
		else
		{
			if (mTargetEntities.Count == 0)
			{
				return;
			}
			SortTargetEntity();
			TrackingWorldEntity ecEntity = null;
			int num = mTargetEntities.Count - 1;
			while (num >= 0)
			{
				ecEntity = mTargetEntities[num];
				if (World.CanClick(ecEntity))
				{
					break;
				}
				num--;
			}
			if (num < 0)
			{
				FindPriorityArea();
				InitTargetEntities();
				return;
			}
			if (!CheckCost(ecEntity))
			{
				World.Broadcast("autoInteraction_lack_of_tili");
				((IMapAutoInteractionHandler)this).Stop();
				return;
			}
			mTargetEntities.RemoveAt(num);
			Pos2d pos = ecEntity.Grid;
			Pos2d.Distance(pos, World.PlayerGrid);
			mClickTargetEntity = ecEntity;
			World.ClickStage(ecEntity);
		}
	}

	

	

	private bool CheckCost(TrackingWorldEntity entity) => World.CheckCosts(entity);

	private void OnEntityStarted(TrackingWorldEntity entity)
	{
		if (IsDirty(entity))
		{
			if (mArea < 0)
			{
				mArea = World.QueryArea(entity.Grid);
			}
			mTargetEntities.Add(entity);
		}
	}

	private void OnEntityRemoved(TrackingWorldEntity entity)
	{
		if (IsDirty(entity))
		{
			if (mClickTargetEntity != null && entity.Id == mClickTargetEntity.Id)
			{
				mClickTargetEntity = null;
			}
			else
			{
				mTargetEntities.Remove(entity);
			}
		}
	}

	private void SortTargetEntity()
	{
		mTargetEntities.Sort(DistanceComp);
	}

	private int DistanceComp(TrackingWorldEntity entityA, TrackingWorldEntity entityB)
	{
		Pos2d gridPos = World.PlayerGrid;
		int num = Pos2d.Distance(entityA.Grid, gridPos);
		return Pos2d.Distance(entityB.Grid, gridPos) - num;
	}

	private bool IsDirty(TrackingWorldEntity ecEntity)
	{
		if (ecEntity == null)
		{
			return false;
		}
		if (!World.HasContainer)
		{
			return false;
		}
		if (!mTargetEntityClassId.Contains(ecEntity.ClassId))
		{
			return false;
		}
		if (!IsVaildEntity(ecEntity))
		{
			return false;
		}
		return true;
	}

	private bool IsVaildEntity(TrackingWorldEntity ecEntity)
	{
		if (!mAutonInteractionSupporter.CheckIsAutoInteractionTarget(ecEntity))
		{
			return false;
		}
		if (mArea != -1 && World.QueryArea(ecEntity.Grid) != mArea)
		{
			return false;
		}
		if (World.IsActivityRefresh(ecEntity))
		{
			return false;
		}
		return true;
	}

	private void UpdateNextSafeTime()
	{
		mNextInteractionSaveTime = Time.time + Config.SafeIntervalTime;
	}
}

}
