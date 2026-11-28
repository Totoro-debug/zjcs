// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{
using System;
using System.Collections.Generic;

using UnityEngine;
using UnityEngine.UI;

public class TreasurePieceTab : ITreasureTab, LoopScrollDataSource
{
	[SerializeField]
	private LoopVerticalScrollRect mLoopRect;

	[NonSerialized]
	public new List<int> Datum;

	protected override void ShowImpl(TreasureTabCatalog catalog)
	{
		base.ShowImpl(catalog);
		mTitle.SetKey("treasure_piece_title");
		((Component)this).gameObject.SetActive(true);
		Services.RefreshTreasures();
		Datum = Services.TreasurePiecesDatum;
		mLoopRect.dataSource = this;
		mLoopRect.totalCount = Datum.Count;
		mLoopRect.RefillCells();
	}

	protected override void OnDisable()
	{
		mLoopRect.ClearCells();
		base.OnDisable();
	}

	public void ProvideData(Transform transform, int index)
	{
		if (index < Datum.Count)
		{
			((Component)transform).GetComponent<TreasurePieceTabItem>().Init(Datum[index]);
		}
	}
}

}
