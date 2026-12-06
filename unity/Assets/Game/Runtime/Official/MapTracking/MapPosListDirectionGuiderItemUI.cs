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
using UnityEngine;
using UnityEngine.UI;

public class MapPosListDirectionGuiderItemUI : AMapPosListDirectionGuiderItem
{
	[SerializeField]
	private Image mIcon;

		[SerializeField]
	private TrackingHeadSlot mSpineSlot;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<MapEntityGuider.HeadUIType> mHeadUI;

	private TrackingDisposableBag mDisposableBag;

	public override void ShowItemIcon(MapBasePosListGuiderData guiderData)
	{
		mDisposableBag = default;
		MapEntityGuider.HeadUIType headUIType = MapEntityGuider.HeadUIType.Icon;
		Sprite result = TrackingResources.AddSprite(ResourceLoader, guiderData.Icon, ref mDisposableBag).Result;
		if ((Object)(object)result != (Object)null)
		{
			mIcon.sprite = result;
			headUIType = MapEntityGuider.HeadUIType.Icon;
		}
		else
		{
			if ((Object)(object)guiderData.GetSpineHead(ResourceLoader, mSpineSlot, ref mDisposableBag) == (Object)null)
			{
				TrackingHead.DestroyActiveChildren(mSpineSlot.PreviewSlot);
				TrackingHead.Create(ResourceLoader, Facts.DefaultHeadPath, mSpineSlot, ref mDisposableBag);
			}
			headUIType = MapEntityGuider.HeadUIType.Spine;
		}
		mHeadUI.SetState(headUIType);
	}

	public override void HideItemIcon()
	{
		mDisposableBag.Dispose();
	}
}

}
