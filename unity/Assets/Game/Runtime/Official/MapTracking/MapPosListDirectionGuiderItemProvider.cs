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

public class MapPosListDirectionGuiderItemProvider : IDirectionGuiderItemProvider, IDirectionGuiderData, IDirectionGuiderTargetKeyProvider
{
	public ITrackingMapWorld World { get; set; }
	public ShowMapRequire Panels { get; set; }
	private AMapPosListDirectionGuiderItem mItemUi;

	private MapBasePosListGuiderData mGuiderData;

	private Vector3 mPosition;

	public DirectionGuiderItemType ItemType => DirectionGuiderItemType.MapPosList;

	public DirectionGuiderItemPriority Priority => DirectionGuiderItemPriority.Medium;

	public DirectionGuiderDataType DataType => DirectionGuiderDataType.MapPosListGuiderData;
	public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager { get; set; }

	public void Show(object obj)
	{
		mGuiderData = obj as MapBasePosListGuiderData;
		if (mGuiderData != null)
		{
			Panels.Show(mGuiderData, (bool succ) =>
			{
				Hide();
			}, null);
		}
		DirectionGuiderDisplayManager.Add(this);
		InitContent();
	}

	public void Hide()
	{
		if (mGuiderData != null)
		{
			mGuiderData = null;
			DirectionGuiderDisplayManager.Remove(this);
			ClearConsoleData();
		}
	}

	public Vector3 GetPosition()
	{
		return mPosition;
	}

	public ADirectionGuiderItemUIBase Borrow()
	{
		_ = mGuiderData.DirectionType;
		foreach (ADirectionGuiderItemUIBase itemUI in DirectionGuiderDisplayManager.GetConfigData(ItemType).ItemUIList)
		{
			AMapPosListDirectionGuiderItem component = ((Component)itemUI).GetComponent<AMapPosListDirectionGuiderItem>();
			if ((Object)(object)component == (Object)null)
			{
				UnityEngine.Debug.LogError("Official playable diagnostic");
			}
			else if (component.MapDirectionType == mGuiderData.DirectionType)
			{
				mItemUi = DirectionGuiderDisplayManager.BorrowItemUI<AMapPosListDirectionGuiderItem>(this, itemUI);
				mItemUi.ShowItemIcon(mGuiderData);
			}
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
		if (mGuiderData == null)
		{
			key = DirectionGuiderTargetKey.None;
			return false;
		}
		key = mGuiderData.GetTargetKey();
		return key.IsValid;
	}

	private void InitContent()
	{
		mPosition = DirectionGuiderUtils.GetCenterTopWorldPos(World.GridToPos, mGuiderData.PosList);
	}

	private void ClearConsoleData()
	{
		DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapPosListGuiderData);
	}
}

}
