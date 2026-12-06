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

public class MapPlayerInteractionTracker : MapTrackingService
{
	public IMapPlayerInteractionTrackerWorld World {get;set;}
	public MapPlayerInteractionTrackerConfig Config {get;set;}
	private int mTargetItem = -1;

	private int mContinueInteractionCount;

	private MapEntityGuiderItemData mMapEntityGuiderItemData;

	private bool mIsTracked;
	public IDirectionGuiderDataManager DirectionGuiderDataManger { get; set; }

	protected override void Initialize()
	{
		base.Initialize();
		mTargetItem = -1;
		mContinueInteractionCount = 0;
		World.StageInteracted += Instance_OnClickSuccessEntity;
	}

	protected override void Dispose()
	{
		ResetInteractionItemRecord();
		if (World != null)
		{
			World.StageInteracted -= Instance_OnClickSuccessEntity;
		}
		base.Dispose();
	}

	private void Instance_OnClickSuccessEntity(TrackingWorldEntity myWorldStage)
	{
		if (World.Player.AutoInteractionLimited || World.IsHosting)
		{
			return;
		}
		if (!World.IsActivityRefresh(myWorldStage))
		{
			if (World.QueryRegionStatus(myWorldStage.Grid) == MapRegionStatus.Private)
			{
				UpdateInteractionItemRecord(myWorldStage, -1);
			}
			else if (CanUpdate())
			{
				UpdateRecord(myWorldStage);
			}
		}
	}

	private void UpdateRecord(TrackingWorldEntity myWorldStage)
	{
		if (World.IsPublicMonsterEntity(myWorldStage.ClassId))
		{
			if (mIsTracked || CanUpdateMonsterEntity(myWorldStage))
			{
				UpdateInteractionItemRecord(myWorldStage, Config.DefualtMonsterTrackItemId);
			}
			return;
		}
		int item = World.InteractionItem(myWorldStage.ClassId);
        if (item > 0) UpdateInteractionItemRecord(myWorldStage, item);
	}

	private void UpdateInteractionItemRecord(TrackingWorldEntity myEntity, int itemId)
	{
		if (itemId <= 0)
		{
			ResetInteractionItemRecord();
			return;
		}
		if (mTargetItem == itemId)
		{
			mTargetItem = itemId;
			mContinueInteractionCount++;
		}
		else
		{
			mTargetItem = itemId;
			mContinueInteractionCount = 1;
		}
		if (mContinueInteractionCount < Config.MinInteractionCountStartAutoTips)
		{
			return;
		}
		if (!IsChanged(mTargetItem))
		{
			return;
		}
		int targetArea = World.QueryArea(myEntity.Grid);
		DirectionGuiderDataManger.RemoveData(DirectionGuiderDataType.MapItemGuiderData);
		if (World.TryMaxPublicAreas(mTargetItem, out var result))
		{
			if (mMapEntityGuiderItemData == null)
			{
				mMapEntityGuiderItemData = new MapEntityGuiderItemData
				{
					Facts = World.Facts,
					RequireCount = 0L
				};
			}
			mIsTracked = true;
			mMapEntityGuiderItemData.AreaList = result;
			mMapEntityGuiderItemData.MapClassId = World.MapClassId;
			mMapEntityGuiderItemData.ItemId = mTargetItem;
			mMapEntityGuiderItemData.Index = FindAreaIndex(result, targetArea);
			DirectionGuiderDataManger.AddData(DirectionGuiderDataType.MapItemGuiderData, mMapEntityGuiderItemData);
		}
	}

	private int FindAreaIndex(List<int> areas, int targetArea)
	{
		int num = 0;
		foreach (int area in areas)
		{
			if (area == targetArea)
			{
				return num;
			}
			num++;
		}
		return 0;
	}

	private bool IsChanged(int itemId)
	{
		if (mMapEntityGuiderItemData == null)
		{
			return true;
		}
		if (!DirectionGuiderDataManger.TryGetData<MapEntityGuiderItemData>(DirectionGuiderDataType.MapItemGuiderData, out var _))
		{
			return true;
		}
		if (mMapEntityGuiderItemData.ItemId != mTargetItem)
		{
			return true;
		}
		return false;
	}

	private void ResetInteractionItemRecord()
	{
		mTargetItem = -1;
		mContinueInteractionCount = 0;
		mIsTracked = false;
		if (DirectionGuiderDataManger.TryGetData<MapEntityGuiderItemData>(DirectionGuiderDataType.MapItemGuiderData, out var obj) && obj == mMapEntityGuiderItemData)
		{
			DirectionGuiderDataManger.RemoveData(DirectionGuiderDataType.MapItemGuiderData);
		}
	}

	private bool CanUpdate()
	{
		if (!DirectionGuiderDataManger.TryGetData<MapEntityGuiderItemData>(DirectionGuiderDataType.MapItemGuiderData, out var obj))
		{
			return true;
		}
		if (obj == mMapEntityGuiderItemData)
		{
			return true;
		}
		if (World.Player.GetItemAmount(obj.ItemId) > obj.RequireCount)
		{
			return true;
		}
		return false;
	}

	private bool CanUpdateMonsterEntity(TrackingWorldEntity monsterEntity)
	{
		if (!DirectionGuiderDataManger.TryGetData<MapEntityGuiderMonsterData>(DirectionGuiderDataType.MapMonsterGuiderData, out var obj))
		{
			return true;
		}
		if (obj is MapEntityGuiderTaskMonsterData mapEntityGuiderTaskMonsterData)
		{
			var (num, num2) = mapEntityGuiderTaskMonsterData.TaskData.GetProgress();
			if (num >= num2)
			{
				return true;
			}
		}
		if (!World.HasStageMonsterData(monsterEntity)) return false;
        World.EvaluateStageMainMonster(monsterEntity);
		_ = obj.MonsterId;
		return false;
	}
}

}
