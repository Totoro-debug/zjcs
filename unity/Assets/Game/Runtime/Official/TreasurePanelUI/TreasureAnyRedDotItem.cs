// Original window ownership and transition order; explicit local player ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureSlotsUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
namespace Zjcs.Official.TreasurePanelUI
{
using System;
using System.Collections.Generic;


using UnityEngine;

public class TreasureAnyRedDotItem : TreasurePlayerRedDotItemBase, ITreasureCollectionTipActor
{
    private ITreasureCollectionTipServices CollectionTips;
    public void ConfigureCollectionTips(ITreasureCollectionTipServices value)=>CollectionTips=value??throw new System.ArgumentNullException(nameof(value));

	[SerializeField]
	private List<TreasureRedDotEnum> mRedDots;

	private ProfessionResourceOperationBag mDisposableBag;

	protected override void OnEnable()
	{

		base.OnEnable();
		CollectionTips.Icons.OnTreasureRefresh += MainPlayer_OnTreasureRefresh;
		CollectionTips.Icons.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		mDisposableBag = new ProfessionResourceOperationBag();
		mDisposableBag.Add(CollectionTips.Icons.SubscribeSettings(OnSettingUpdate));
	}

	protected override void OnDisable()
	{
		mDisposableBag.Dispose();
		if (CollectionTips.Icons.PlayerAvailable)
		{
			CollectionTips.Icons.OnTreasureRefresh -= MainPlayer_OnTreasureRefresh;
			CollectionTips.Icons.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.OnDisable();
	}

	public override bool ShowRedDot()
	{
		return CollectionTips.AnyTreasureTip(mRedDots,CollectionTips.Icons.AutoMergeWhenLevelUp,CollectionTips.Icons.AwakeAutoMergeEnable);
	}

	protected void MainPlayer_OnItemCountUpdate(IProfessionItemData itemData, long preCount, object sourceData)
	{
		if (CollectionTips.IsAnyTipInventoryItem(itemData))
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
