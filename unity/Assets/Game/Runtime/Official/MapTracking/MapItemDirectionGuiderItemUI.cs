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

public class MapItemDirectionGuiderItemUI : ADirectionGuiderItemUIBase
{
	[SerializeField]
	private Transform mIconSlot;

	private ItemIcon mItemIcon;
	public ITrackingItemIcons ItemIconManager { get; set; }

	public void ShowItemIcon(int itemId)
	{
		if ((Object)(object)mItemIcon != (Object)null)
		{
			ItemIconManager.RecycleIcon(mItemIcon);
			mItemIcon = null;
		}
		mItemIcon = ItemIconManager.GetIcon(itemId, mIconSlot).HideText().HideBottomText();
	}
}

}
