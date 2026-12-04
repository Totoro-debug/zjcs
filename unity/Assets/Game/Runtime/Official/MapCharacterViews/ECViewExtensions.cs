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
using UnityEngine;

namespace Zjcs.Official.MapCharacterViews
{
public static class ECViewExtensions
{
	public static T GetECView<T>(this MyEntity entity) where T : class, IECView
	{
		if ((Object)(object)entity == (Object)null)
		{
			return null;
		}
		ECViewDriver componentInChildren = ((Component)entity).GetComponentInChildren<ECViewDriver>(true);
		if (!((Object)(object)componentInChildren != (Object)null))
		{
			return null;
		}
		return componentInChildren.GetView<T>();
	}
}
}
