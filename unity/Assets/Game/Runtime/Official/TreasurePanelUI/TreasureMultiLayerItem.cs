// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{
using UnityEngine;

public class TreasureMultiLayerItem : Zjcs.Official.ItemFilterListUI.BaseMultiLayerItem
{
	public ItemIconTreasurePanel ItemIcon;

	public ItemIconTreasurePiecePanel ItemIconPiece;

	public ItemIconTreasurePanel GetItemIcon()
	{
		((Component)ItemIcon).gameObject.SetActive(true);
		((Component)ItemIconPiece).gameObject.SetActive(false);
		return ItemIcon;
	}

	public ItemIconTreasurePiecePanel GetItemIconPiece()
	{
		((Component)ItemIcon).gameObject.SetActive(false);
		((Component)ItemIconPiece).gameObject.SetActive(true);
		return ItemIconPiece;
	}
}

}
