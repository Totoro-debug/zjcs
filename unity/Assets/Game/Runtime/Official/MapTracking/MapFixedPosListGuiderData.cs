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

public class MapFixedPosListGuiderData : MapBasePosListGuiderData
{
	public Pos2d Pos;

	private List<Pos2d> mPosList;

	public override MapEntityGuiderType GuiderType => MapEntityGuiderType.PosList;

	public override List<Pos2d> PosList
	{
		get
		{
			if (mPosList == null)
			{
				mPosList = new List<Pos2d>();
				mPosList.Add(Pos);
			}
			return mPosList;
		}
	}

	public override string Icon => Facts.DefaultHeadPath;

	public int GetMapClassId()
	{
		return MapClassId;
	}

	public override GameObject GetSpineHead(ITrackingResources resourceLoader, TrackingHeadSlot spineSlot, ref TrackingDisposableBag disposableBag)
	{
		return null;
	}

	public override bool IsTargetEntity(ITrackingEntity ecEntity)
	{
		return true;
	}
}

}
