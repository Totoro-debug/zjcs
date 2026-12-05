// Complete selected current source; see current entity-radar-view receipt.
namespace Zjcs.Official.EntityRadar
{
using System;
using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer=Zjcs.Official.EntityContainers.MyContainer;
using IEventReceiver=Zjcs.Official.World.Map13EntityEvents.IEventReceiver;
public abstract class MapControllerEntityRadarTipProviderBase
{
	public ECMapControllerEntityRadarView MyOwnerRadar { get; protected set; }

	public MapControllerEntityRadarTipProviderBase(IMapControllerEntityRadarSupport radarSupport)
	{
	}

	public abstract void EntityEnter(ECMapControllerEntityRadarView radar, IMapControllerEntityRadarSupport support, bool isInstance = false);

	public abstract void EntityLeave(ECMapControllerEntityRadarView radar, IMapControllerEntityRadarSupport support);

	public virtual void OnDisable()
	{
	}
}

}
