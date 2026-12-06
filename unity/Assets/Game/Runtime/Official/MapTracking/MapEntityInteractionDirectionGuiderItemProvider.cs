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

public class MapEntityInteractionDirectionGuiderItemProvider : IDirectionGuiderItemProvider, IDirectionGuiderData, IDirectionGuiderTargetKeyProvider
{
	public ITrackingMapWorld World { get; set; }
	public ShowMapRequire Panels { get; set; }
	private EntityInteractionDirectionGuiderItemUI mItemUi;

	private MapBasePosListGuiderData mGuiderData;

	private Vector3 mPosition;

	public DirectionGuiderItemType ItemType => DirectionGuiderItemType.EntityInteraction;

	public DirectionGuiderItemPriority Priority => DirectionGuiderItemPriority.Medium;

	public DirectionGuiderDataType DataType => DirectionGuiderDataType.MapEntityInteractionGuiderData;
	public IDirectionGuiderDataManager DirectionGuiderDataManager { get; set; }
	public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager { get; set; }

	public void Show(object obj)
	{
		if (World != null)
		{
			World.StageInteracted += Instance_OnStageInteractive;
		}
		World.EntityDestroyed += Container_OnEntityDestroy;
		mGuiderData = obj as MapBasePosListGuiderData;
		if (!mGuiderData.IsVaild())
		{
			World.InvalidTarget(mGuiderData);
			Hide();
		}
		else
		{
			DirectionGuiderDisplayManager.Add(this);
			InitContent();
		}
	}

	public void Hide()
	{
		if (World != null)
		{
			World.StageInteracted -= Instance_OnStageInteractive;
		}
		World.EntityDestroyed -= Container_OnEntityDestroy;
		if (mGuiderData != null)
		{
			mGuiderData = null;
			DirectionGuiderDisplayManager.Remove(this);
			ClearConsoleData();
		}
	}

	private void Instance_OnStageInteractive(TrackingWorldEntity worldStage)
	{
		if (mGuiderData != null && mGuiderData.IsTargetEntity(worldStage))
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
			mItemUi = DirectionGuiderDisplayManager.BorrowItemUI<EntityInteractionDirectionGuiderItemUI>(this, configData.ItemUIList[0]);
			mItemUi.ShowItemIcon(mGuiderData);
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
		DirectionGuiderDataManager.RemoveData(DirectionGuiderDataType.MapEntityInteractionGuiderData);
	}

	public void Container_OnEntityDestroy(TrackingWorldEntity entity)
	{
		if (mGuiderData != null && mGuiderData.IsTargetEntity(entity))
		{
			Hide();
		}
	}
}

}
