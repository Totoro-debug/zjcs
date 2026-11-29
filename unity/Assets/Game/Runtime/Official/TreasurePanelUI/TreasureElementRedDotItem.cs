using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
namespace Zjcs.Official.TreasurePanelUI
{
using System;
using System.Collections.Generic;
using UnityEngine;

public class TreasureElementRedDotItem : TreasurePlayerRedDotItemBase, ITreasureElementTabActor
{
    private ITreasureElementTabServices ElementServices;
    public void ConfigureElement(ITreasureElementTabServices services)=>ElementServices=services??throw new ArgumentNullException(nameof(services));

	[SerializeField]
	private ElementType mElementType;

	[SerializeField]
	private List<TreasureRedDotEnum> mRedDots;

	private ProfessionResourceOperationBag mDisposableBag;

	protected override void OnEnable()
	{

		base.OnEnable();
		ElementServices.Icons.OnTreasureRefresh += MainPlayer_OnTreasureRefresh;
		ElementServices.Icons.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		mDisposableBag = new ProfessionResourceOperationBag();
		mDisposableBag.Add(ElementServices.Icons.SubscribeSettings(OnSettingUpdate));
	}

	protected override void OnDisable()
	{
		mDisposableBag.Dispose();
		if (ElementServices.Icons.PlayerAvailable)
		{
			ElementServices.Icons.OnTreasureRefresh -= MainPlayer_OnTreasureRefresh;
			ElementServices.Icons.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.OnDisable();
	}

	public override bool ShowRedDot()
	{
		return ElementServices.ShowElementTip((int)mElementType,mRedDots,ElementServices.AutoMergeWhenLevelUp,ElementServices.AwakeAutoMergeEnable);
	}

	private void MainPlayer_OnItemCountUpdate(IProfessionItemData itemData, long preCount, object sourceData)
	{
		if (ElementServices.Icons.IsPromotionItem(itemData))
		{
			SetDirty();
		}
	}

	private void MainPlayer_OnTreasureRefresh(IProfessionItemData itemData, bool isNew)
	{
		SetDirty();
	}

	private void OnSettingUpdate()
	{
		SetDirty();
	}
}

}
