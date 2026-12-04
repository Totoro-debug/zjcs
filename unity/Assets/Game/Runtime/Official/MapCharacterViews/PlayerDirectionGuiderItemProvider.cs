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
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapCharacterViews
{
public class PlayerDirectionGuiderItemProvider : IDirectionGuiderItemProvider
{
	private IMyMapController mMapController;

	private Component mItemUi;

	private IDirectionGuiderDisplayManager mDirectionGuiderDisplayManager;

	public DirectionGuiderItemType ItemType => DirectionGuiderItemType.Player;

	public DirectionGuiderItemPriority Priority => DirectionGuiderItemPriority.High;

	public PlayerDirectionGuiderItemProvider(IDirectionGuiderDisplayManager directionGuiderDisplayManager, IMyMapController myMapController)
	{
		mDirectionGuiderDisplayManager = directionGuiderDisplayManager;
		mMapController = myMapController;
	}

	public Vector3 GetPosition()
	{
		return mMapController.WorldPos;
	}

	public Component Borrow()
	{
		if ((Object)(object)mItemUi == (Object)null)
		{
			MapDirectionGuiderConfig configData = mDirectionGuiderDisplayManager.GetConfigData(ItemType);
			mItemUi = mDirectionGuiderDisplayManager.BorrowItemUI<Component>(this, configData.ItemUIList[0]);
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
