// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{
using System.Collections.Generic;

using UnityEngine;
using UnityEngine.UI;

public class TreasureSuitTab : ITreasureTab, LoopScrollDataSource
{
	[SerializeField]
	private LoopVerticalScrollRect mLoopRect;

	protected override void ShowImpl(TreasureTabCatalog catalog)
	{
		base.ShowImpl(catalog);
		mTitle.SetKey("treasure_summary_title");
		((Component)this).gameObject.SetActive(true);
		Services.RefreshTreasures();
		Datum = new List<TreasureRowData>(Services.TreasureSummaryDatum);
		mLoopRect.ClearCells();
		mLoopRect.dataSource = this;
		mLoopRect.totalCount = Datum.Count;
		mLoopRect.RefillCells();
	}

	protected override void OnDisable()
	{
		mLoopRect.ClearCells();
		base.OnDisable();
	}

	public void ProvideData(Transform transform, int idx)
	{
		((Component)transform).GetComponent<TreasureRow>().Init(Datum[idx]);
	}
}

}
