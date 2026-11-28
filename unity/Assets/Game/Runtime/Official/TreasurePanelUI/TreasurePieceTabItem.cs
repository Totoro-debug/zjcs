// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{

using UnityEngine;

public class TreasurePieceTabItem : UIBase, ITreasurePanelActor
{
    private ITreasurePanelServices services;
    private ITreasurePanelServices Services => services ?? throw new System.InvalidOperationException("Bind original treasure panel services before activation.");
    public void Configure(ITreasurePanelServices value) => services = value ?? throw new System.ArgumentNullException(nameof(value));

	[SerializeField]
	private Transform mSlot;

	[SerializeField]
	private ItemIconTreasurePiece mItemIcon;

	private IProfessionItemData mItemData;

	public void Init(int classId)
	{
		mItemData = Services.Icons.GetItemById(classId);
		mItemIcon.Init(mItemData);
		mItemIcon.SetProgress();
		mItemIcon.SetClickPopupInfoDialog();
	}
}

}
