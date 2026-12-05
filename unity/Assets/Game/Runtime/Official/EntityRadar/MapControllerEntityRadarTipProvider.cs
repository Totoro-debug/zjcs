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

public class MapControllerEntityRadarTipProvider : MapControllerEntityRadarTipProviderBase, IRadarRemoveEntityReceiver, IEventReceiver
{
	protected IMapControllerEntityRadarSupport mRadarSupport;

	public MapControllerEntityRadarTipProvider(IMapControllerEntityRadarSupport radarSupport)
		: base(radarSupport)
	{
		mRadarSupport = radarSupport;
	}

	public override void EntityEnter(ECMapControllerEntityRadarView radar, IMapControllerEntityRadarSupport support, bool isInstance = false)
	{
		MyOwnerRadar = radar;
		radar.AddTip(support, support.RadarTipPrefab);
		mRadarSupport.RemovalEvents.Add(this);
	}

	public override void EntityLeave(ECMapControllerEntityRadarView radar, IMapControllerEntityRadarSupport support)
	{
		RemoveEntityTip(radar, support, immidietaly: false);
	}

	private void RemoveEntityTip(ECMapControllerEntityRadarView radar, IMapControllerEntityRadarSupport support, bool immidietaly)
	{
		if (radar != null)
		{
			mRadarSupport.RemovalEvents.Remove(this);
			radar.RemoveTip(support.MyEntity, immidietaly);
			MyOwnerRadar = null;
		}
	}

	public override void OnDisable()
	{
		mRadarSupport.RemovalEvents.Remove(this);
		base.OnDisable();
	}

	void IRadarRemoveEntityReceiver.Container_OnEntityRemove(ECViewEntityData entity, object data)
	{
		if (!(mRadarSupport.MyEntity.Id != entity.Id))
		{
			RemoveEntityTip(MyOwnerRadar, mRadarSupport, immidietaly: true);
		}
	}
}

}
