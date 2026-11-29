// Original window ownership and transition order; explicit local player ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureSlotsUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
namespace Zjcs.Official.TreasurePanelUI
{

using UnityEngine;

public class TreasurePieceAnyRedDotItem : TreasurePlayerRedDotItemBase, ITreasureCollectionTipActor
{
    private ITreasureCollectionTipServices CollectionTips;
    public void ConfigureCollectionTips(ITreasureCollectionTipServices value)=>CollectionTips=value??throw new System.ArgumentNullException(nameof(value));

	[SerializeField]
	private ElementType ElementType;

	protected override void OnEnable()
	{
		base.OnEnable();
		CollectionTips.Icons.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	protected override void OnDisable()
	{
		if (CollectionTips.Icons.PlayerAvailable)
		{
			CollectionTips.Icons.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.OnDisable();
	}

	public override bool ShowRedDot()
	{
		return CollectionTips.PieceTip((int)ElementType);
	}

	protected void MainPlayer_OnItemCountUpdate(IProfessionItemData itemData, long preCount, object sourceData)
	{
		if (CollectionTips.Icons.IsPromotionItem(itemData))
		{
			Refresh();
		}
	}
}

}
