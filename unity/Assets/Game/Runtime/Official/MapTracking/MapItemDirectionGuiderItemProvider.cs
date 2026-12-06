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
using System;
using System.Collections.Generic;
using UnityEngine;

public class MapItemDirectionGuiderItemProvider : IDirectionGuiderItemProvider, IDirectionGuiderData, IDirectionGuiderTargetKeyProvider
{
	public ITrackingMapWorld World { get; set; }
	public ShowMapRequire Panels { get; set; }
	private MapItemDirectionGuiderItemUI mItemUi;

	private MiniMapResourcePointManager mResourcePointManager;

	private MapEntityGuiderItemData mMapEntityGuiderItemData;

	private TrackingItemInfo mItemInfo;

	private int mIndex;

	private HashSet<int> mRefreshGroupSet = new HashSet<int>();

	private Vector3 mPosition;

	private Pos2d mGridPos;

	public DirectionGuiderItemType ItemType => DirectionGuiderItemType.MapItem;

	public DirectionGuiderItemPriority Priority => DirectionGuiderItemPriority.Medium;

	public DirectionGuiderDataType DataType => DirectionGuiderDataType.MapItemGuiderData;
	public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager { get; set; }

	public void Show(object obj)
	{
		World.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		mMapEntityGuiderItemData = obj as MapEntityGuiderItemData;
		Panels.Show(mMapEntityGuiderItemData, null, SwitchNextArea);
		DirectionGuiderDisplayManager.Add(this);
		InitContent();
	}

	public void Hide()
	{
		if (World.Player != null)
		{
			World.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		if (mMapEntityGuiderItemData == null)
		{
			return;
		}
		if ((Object)(object)Panels != (Object)null)
		{
			Panels.Hide(mMapEntityGuiderItemData.GuiderType);
		}
		DirectionGuiderDisplayManager.Remove(this);
		foreach (int item in mRefreshGroupSet)
		{
			mResourcePointManager.CancelSelect(item, guide: true);
		}
		mRefreshGroupSet.Clear();
		mMapEntityGuiderItemData = null;
		ClearConsoleData();
	}

	private void MainPlayer_OnItemCountUpdate(TrackingPlayerItem itemData, long preCount, object sourceData)
	{
		if (World.ItemDirectionTriggerTypes.Contains(itemData.Info.ItemType) && (itemData.Info.ClassId == mItemInfo.ClassId || itemData.Info.ClassId == mItemInfo.AgioItemId))
		{
			Hide();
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
			mItemUi = DirectionGuiderDisplayManager.BorrowItemUI<MapItemDirectionGuiderItemUI>(this, configData.ItemUIList[0]);
			mItemUi.ShowItemIcon(mMapEntityGuiderItemData.ItemId);
		}
		return mItemUi;
	}

	public void Return()
	{
		if (!((Object)(object)mItemUi == (Object)null))
		{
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
		if (mMapEntityGuiderItemData == null || mGridPos == Pos2d.Zero)
		{
			key = DirectionGuiderTargetKey.None;
			return false;
		}
		key = DirectionGuiderTargetKey.FromPos(mGridPos, mMapEntityGuiderItemData.MapClassId);
		return key.IsValid;
	}

	private void InitContent()
	{
		mResourcePointManager = World.ResourcePoints;
		mItemInfo = World.Facts.Item(mMapEntityGuiderItemData.ItemId);
		mResourcePointManager.GetRefreshGroupSetByItemId(mMapEntityGuiderItemData.ItemId, mRefreshGroupSet);
		mIndex = mMapEntityGuiderItemData.Index;
		if (mRefreshGroupSet.Count <= 0)
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
		}
		int count = mMapEntityGuiderItemData.AreaList.Count;
		if (mMapEntityGuiderItemData.AreaList.Count != 0)
		{
			foreach (int item in mRefreshGroupSet)
			{
				mResourcePointManager.Select(item, guide: true, mItemInfo.Icon);
			}
			int area = 0;
			if (mIndex >= 0 && mIndex < count)
			{
				area = mMapEntityGuiderItemData.AreaList[mIndex];
			}
			mMapEntityGuiderItemData.AreaList.Sort(Compare);
			mIndex = mMapEntityGuiderItemData.AreaList.FindIndex((int x) => x == area);
			mMapEntityGuiderItemData.Index = mIndex;
			InitPosition(area);
		}
		else
		{
			Hide();
		}
	}

	private void InitPosition(int area)
	{
		if (mRefreshGroupSet.Count <= 0)
		{
			return;
		}
		Pos2d pos2d = Pos2d.Zero;
		Pos2d gridPos = World.PlayerGrid;
		int num = int.MaxValue;
		foreach (int item in mRefreshGroupSet)
		{
			AreaMiniMapResourcePointData selectResourcePointDatas = mResourcePointManager.GetSelectResourcePointDatas(item, area);
			if (selectResourcePointDatas == null || selectResourcePointDatas.Datas.Count <= 0)
			{
				continue;
			}
			foreach (MiniMapResourcePointData data in selectResourcePointDatas.Datas)
			{
				int num2 = Pos2d.Distance(data.PointPos, gridPos);
				if (num2 < num)
				{
					num = num2;
					pos2d = data.PointPos;
				}
			}
		}
		if (pos2d == Pos2d.Zero)
		{
			pos2d = World.ItemRegionCenter(area, mMapEntityGuiderItemData.MapClassId, mMapEntityGuiderItemData.ItemId);
		}
		mGridPos = pos2d;
		mPosition = World.GridToPos(pos2d);
		UnityEngine.Debug.LogWarning("Official playable diagnostic");
		UnityEngine.Debug.LogWarning("Official playable diagnostic");
	}

	private void SwitchNextArea()
	{
		if (mMapEntityGuiderItemData.AreaList.Count != 0)
		{
			mIndex = (mIndex + 1) % mMapEntityGuiderItemData.AreaList.Count;
			mMapEntityGuiderItemData.Index = mIndex;
			InitPosition(mMapEntityGuiderItemData.AreaList[mIndex]);
			mItemUi.FocusViewPos();
		}
		else
		{
			Hide();
		}
	}

	private int Compare(int x, int y)
	{
		bool flag = false;
		bool flag2 = false;
		foreach (int item in mRefreshGroupSet)
		{
			if (!flag)
			{
				flag = mResourcePointManager.GetSelectResourcePointDatas(item, x) != null;
			}
			if (!flag2)
			{
				flag2 = mResourcePointManager.GetSelectResourcePointDatas(item, y) != null;
			}
		}
		return (Convert.ToInt32(flag2) - Convert.ToInt32(flag)) * 1000 + (y - x);
	}

	private void ClearConsoleData()
	{
		DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapItemGuiderData);
	}
}

}
