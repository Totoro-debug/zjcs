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
using System.Collections.Generic;
using UnityEngine;

public abstract class MapBasePosListGuiderData : MapEntityGuiderData
{
	public enum MapDirectionType
	{
		Entity,
		MapRegion
	}

	public MapDirectionType DirectionType;

	public abstract List<Pos2d> PosList { get; }

	public abstract GameObject GetSpineHead(ITrackingResources resourceLoader, TrackingHeadSlot mapDialogIconPreviewSlot, ref TrackingDisposableBag disposableBag);

	public abstract bool IsTargetEntity(ITrackingEntity ecEntity);

	public virtual bool IsVaild()
	{
		return true;
	}

	public virtual DirectionGuiderTargetKey GetTargetKey()
	{
		List<Pos2d> posList = PosList;
		if (posList == null || posList.Count == 0)
		{
			return DirectionGuiderTargetKey.None;
		}
		return DirectionGuiderTargetKey.FromPos(DirectionGuiderUtils.GetCenterTopPos(posList), MapClassId);
	}
}

}
