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

public abstract class ITreasureTab : MonoBehaviour, ITreasurePanelActor
{
    private ITreasurePanelServices services;
    protected ITreasurePanelServices Services => services ?? throw new System.InvalidOperationException("Bind original treasure panel services before activation.");
    public void Configure(ITreasurePanelServices value) => services = value ?? throw new System.ArgumentNullException(nameof(value));

	[SerializeField]
	protected PanelTitle mTitle;

	public List<TreasureRowData> Datum = new List<TreasureRowData>();

	protected virtual void OnDisable()
	{
		Datum.Clear();
	}

	public void Show(TreasureTabCatalog catalog)
	{
		Datum.Clear();
		((Component)this).gameObject.SetActive(true);
		ShowImpl(catalog);
	}

	protected virtual void ShowImpl(TreasureTabCatalog catalog)
	{
	}

	public virtual void Hide()
	{
		((Component)this).gameObject.SetActive(false);
	}
}

}
