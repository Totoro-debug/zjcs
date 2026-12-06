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

public class EntityInteractionDirectionGuiderItemUI : ADirectionGuiderItemUIBase
{
	[SerializeField]
	private Image mIcon;

		[SerializeField]
	private TrackingHeadSlot mSpineSlot;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<MapEntityGuider.HeadUIType> mHeadUI;

	private TrackingDisposableBag mDisposableBag;

	public void ShowItemIcon(MapBasePosListGuiderData guiderData)
	{
		mDisposableBag = default;
		MapEntityGuider.HeadUIType headUIType = MapEntityGuider.HeadUIType.Icon;
		_ = guiderData.MapClassId;
		if ((Object)(object)guiderData.GetSpineHead(ResourceLoader, mSpineSlot, ref mDisposableBag) != (Object)null)
		{
			headUIType = MapEntityGuider.HeadUIType.Spine;
		}
		else
		{
			mIcon.sprite = TrackingResources.AddSprite(ResourceLoader, guiderData.Icon, ref mDisposableBag).Result;
			headUIType = MapEntityGuider.HeadUIType.Icon;
		}
		mHeadUI.SetState(headUIType);
	}

	public void HideItemIcon()
	{
		mDisposableBag.Dispose();
	}
}

}
