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
public interface IDirectionGuiderItemProvider
{
	DirectionGuiderItemType ItemType { get; }

	DirectionGuiderItemPriority Priority { get; }

	Vector3 GetPosition();

	Component Borrow();

	void Return();

	IDirectionGuiderItemProvider GetNextShow(List<IDirectionGuiderItemProvider> providers);
}
}
