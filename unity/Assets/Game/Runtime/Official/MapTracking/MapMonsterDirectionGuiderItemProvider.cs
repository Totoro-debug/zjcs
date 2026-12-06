using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMap;
using System.Collections.Generic;
using UnityEngine;

public class MapMonsterDirectionGuiderItemProvider : IDirectionGuiderItemProvider, IDirectionGuiderData, IDirectionGuiderTargetKeyProvider
{
	public ITrackingMapWorld World { get; set; }
	public ShowMapRequire Panels { get; set; }
	private MiniMapResourcePointManager mResourcePointManager;

	private MapMonsterDirectionGuiderItemUI mItemUi;

	private MapEntityGuiderMonsterData mMonsterData;

	private TrackingWorldEntity mTargetEntity;

	private int mIndex;

	private Vector3 mPosition;

	private Pos2d mGridPos;

	private HashSet<int> mRefreshGroupSet = new HashSet<int>();

	public DirectionGuiderItemType ItemType => DirectionGuiderItemType.MapMonster;

	public DirectionGuiderItemPriority Priority => DirectionGuiderItemPriority.Medium;

	public DirectionGuiderDataType DataType => DirectionGuiderDataType.MapMonsterGuiderData;
	public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager { get; set; }

	public void Show(object obj)
	{
		World.EntityAdded += MyContainer_OnEntityAdd;
		World.EntityRemoved += MyContainer_OnEntityRemove;
		mMonsterData = obj as MapEntityGuiderMonsterData;
		Panels.Show(mMonsterData, null, SwitchNextArea);
		DirectionGuiderDisplayManager.Add(this);
		InitContent();
	}

	public void Hide()
	{
		if (World != null)
		{
			World.EntityAdded -= MyContainer_OnEntityAdd;
			World.EntityRemoved -= MyContainer_OnEntityRemove;
		}
		if (mMonsterData == null)
		{
			return;
		}
		if ((Object)(object)mResourcePointManager != (Object)null)
		{
			foreach (int item in mRefreshGroupSet)
			{
				mResourcePointManager.CancelSelect(item, guide: true);
			}
		}
		mRefreshGroupSet.Clear();
		if ((Object)(object)Panels != (Object)null)
		{
			Panels.Hide(mMonsterData.GuiderType);
		}
		DirectionGuiderDisplayManager.Remove(this);
		mMonsterData = null;
		mTargetEntity = null;
		ClearConsoleData();
	}

	private void MyContainer_OnEntityAdd(TrackingWorldEntity myEntity)
	{
		if (mMonsterData != null && !(mTargetEntity != null))
		{
			RefreshEntityPos(mMonsterData.AreaList[mIndex]);
		}
	}

	private void MyContainer_OnEntityRemove(TrackingWorldEntity myEntity)
	{
		if (mMonsterData != null && !(mTargetEntity == null) && !(myEntity.Id != mTargetEntity.Id))
		{
			mTargetEntity = null;
			RefreshEntityPos(mMonsterData.AreaList[mIndex]);
		}
	}

	public Vector3 GetPosition()
	{
		return mPosition;
	}

	public ADirectionGuiderItemUIBase Borrow()
	{
		if ((Object)(object)mItemUi == (Object)null)
		{
			DirectionGuiderDisplayConfig.ConfigData configData = DirectionGuiderDisplayManager.GetConfigData(ItemType);
			mItemUi = DirectionGuiderDisplayManager.BorrowItemUI<MapMonsterDirectionGuiderItemUI>(this, configData.ItemUIList[0]);
			mItemUi.ShowIconImage(mMonsterData.MonsterId);
		}
		return mItemUi;
	}

	public void Return()
	{
		if (!((Object)(object)mItemUi == (Object)null))
		{
			mItemUi.HideItemIcon();
			DirectionGuiderDisplayManager.ReturnItemUI(mItemUi);
			mItemUi = null;
		}
	}

	public IDirectionGuiderItemProvider GetNextShow(List<IDirectionGuiderItemProvider> providers)
	{
		return null;
	}

	public bool TryGetTargetKey(out DirectionGuiderTargetKey key)
	{
		if (mMonsterData == null || mGridPos == Pos2d.Zero)
		{
			key = DirectionGuiderTargetKey.None;
			return false;
		}
		key = DirectionGuiderTargetKey.FromPos(mGridPos, mMonsterData.MapClassId);
		return key.IsValid;
	}

	private void InitContent()
	{
		mResourcePointManager = World.ResourcePoints;
		mResourcePointManager.GetRefreshGroupSetByMonsterId(mMonsterData.MonsterId, mRefreshGroupSet);
		mIndex = mMonsterData.Index;
		if (mRefreshGroupSet.Count <= 0)
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
		}
		if (mMonsterData.AreaList.Count > 0)
		{
			foreach (int item in mRefreshGroupSet)
			{
				mResourcePointManager.Select(item, guide: true);
			}
			int area = mMonsterData.AreaList[mIndex];
			RefreshEntityPos(area);
		}
		else
		{
			Hide();
		}
	}

	private void RefreshEntityPos(int area)
	{
		HashSet<int>.Enumerator enumerator = mRefreshGroupSet.GetEnumerator();
		enumerator.MoveNext();
		AreaMiniMapResourcePointData selectResourcePointDatas = mResourcePointManager.GetSelectResourcePointDatas(enumerator.Current, area);
		Pos2d grid;
		if (selectResourcePointDatas != null && selectResourcePointDatas.Datas.Count > 0)
		{
			grid = selectResourcePointDatas.Datas[0].PointPos;
		}
		else
		{
			List<Pos2d> list = World.RegionPositions(area);
			if (!World.IsNormalMonster(mMonsterData.MonsterId))
			{
				if (!World.TryMonsterEntities(mMonsterData.MonsterId, out var entities))
				{
					return;
				}
				list = GetMinDistanceEntityPosList(area, entities);
				if (list == null)
				{
					return;
				}
			}
			grid = DirectionGuiderUtils.GetCenterPos(list);
		}
		mGridPos = grid;
		mPosition = World.GridToPos(grid);
	}

	private List<Pos2d> GetMinDistanceEntityPosList(int area, IEnumerable<TrackingWorldEntity> entities)
    {
        Pos2d gridPos = World.PlayerGrid;
        int num = int.MaxValue;
        TrackingWorldEntity ecEntity = null;
        mTargetEntity = null;
        foreach (TrackingWorldEntity entity in entities)
        {
            if (entity.Area == area)
            {
                int num2 = Pos2d.Distance(gridPos, entity.Grid);
                if (num2 < num) { num = num2; ecEntity = entity; }
            }
        }
        if (ecEntity == null) return null;
        mTargetEntity = World.FindEntity(ecEntity.Id);
        List<Pos2d> list = new List<Pos2d>();
        foreach (Pos2d item in ecEntity.BodyOffsets) list.Add(ecEntity.Grid + item);
        return list;
    }

	private void SwitchNextArea()
	{
		if (mMonsterData.AreaList.Count > 0)
		{
			mIndex = (mIndex + 1) % mMonsterData.AreaList.Count;
			mMonsterData.Index = mIndex;
			RefreshEntityPos(mMonsterData.AreaList[mIndex]);
			mItemUi.FocusViewPos();
		}
		else
		{
			Hide();
		}
	}

	private void ClearConsoleData()
	{
		DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapMonsterGuiderData);
	}
}

}
