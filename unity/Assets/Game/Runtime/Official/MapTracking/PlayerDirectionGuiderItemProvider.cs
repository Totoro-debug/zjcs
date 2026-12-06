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

public class PlayerDirectionGuiderItemProvider : IDirectionGuiderItemProvider
{
	private ITrackingMapWorld mMapController;

	private ADirectionGuiderItemUIBase mItemUi;

	private IDirectionGuiderDisplayManager mDirectionGuiderDisplayManager;

	public DirectionGuiderItemType ItemType => DirectionGuiderItemType.Player;

	public DirectionGuiderItemPriority Priority => DirectionGuiderItemPriority.High;

	public PlayerDirectionGuiderItemProvider(IDirectionGuiderDisplayManager directionGuiderDisplayManager, ITrackingMapWorld myMapController)
	{
		mDirectionGuiderDisplayManager = directionGuiderDisplayManager;
		mMapController = myMapController;
	}

	public Vector3 GetPosition()
	{
		return mMapController.WorldPos;
	}

	public ADirectionGuiderItemUIBase Borrow()
	{
		if ((Object)(object)mItemUi == (Object)null)
		{
			DirectionGuiderDisplayConfig.ConfigData configData = mDirectionGuiderDisplayManager.GetConfigData(ItemType);
			mItemUi = mDirectionGuiderDisplayManager.BorrowItemUI<ADirectionGuiderItemUIBase>(this, configData.ItemUIList[0]);
		}
		return mItemUi;
	}

	public void Return()
	{
		if (!((Object)(object)mItemUi == (Object)null))
		{
			mDirectionGuiderDisplayManager.ReturnItemUI(mItemUi);
			mItemUi = null;
		}
	}

	public IDirectionGuiderItemProvider GetNextShow(List<IDirectionGuiderItemProvider> providers)
	{
		return null;
	}
}

}
