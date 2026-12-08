// Complete original merge controller; application services explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.ItemFilterListUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using Object = UnityEngine.Object;
namespace Zjcs.Official.ItemMergeUI {

public class MergePanel : MonoBehaviour, IWindowOperator
{
    private IItemMergeViewServices services;
    private IItemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original merge UI services before initialization.");
    public void Configure(IItemMergeViewServices value) { if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original merge page while inactive."); services = value ?? throw new ArgumentNullException(nameof(value)); MergeDetailPanel.Configure(value); OnDisable(); }

	public GameObject EmptyPanel;

	public Button EmptyBtn;

	public Button ShowListBtn;

	public MergeDetailPanel MergeDetailPanel;

	private int mItemId;

	public GameObject Operator => ((Component)this).gameObject;

	private void Awake()
	{
		((UnityEvent)EmptyBtn.onClick).AddListener((UnityAction)ShowMergeList);
		((UnityEvent)ShowListBtn.onClick).AddListener((UnityAction)ShowMergeList);
	}

	private void OnDisable()
	{
		mItemId = 0;
		SetPanelActive(isEmpty: true);
	}

	public void ShowDetailPanel(int itemId, long requireCount)
	{
		mItemId = itemId;
		SelectMergeItem(itemId, requireCount);
	}

	private void ShowMergeList()
	{
		Services.PopupTargets((ComposeTargetDialog p) =>
		{
			p.Init(ComposeTargetSelectCallback, mItemId);
		});
	}

	private void SelectMergeItem(int itemId, long requireCount = 0L)
	{
		mItemId = itemId;
		SetPanelActive(isEmpty: false);
		MergeDetailPanel.Init(itemId, requireCount);
	}

	private void ComposeTargetSelectCallback(int itemId)
	{
		SelectMergeItem(itemId, 0L);
		Services.CloseTargets();
	}

	private void SetPanelActive(bool isEmpty)
	{
		EmptyPanel.SetActive(isEmpty);
		((Component)MergeDetailPanel).gameObject.SetActive(!isEmpty);
	}
}

}
