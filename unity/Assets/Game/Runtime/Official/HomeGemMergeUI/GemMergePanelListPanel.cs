// Original official controller adapter; resource identity is resolved from installed assets.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.EquipmentUI;
using NonStackableGemData = Zjcs.Official.HomeGemMergeUI.HomeGemMergeItemData;
using ItemInfo = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeItemInfo;
using GemMergeInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRule;
using GemPartInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergePartInfo;
using GemType = System.Int32;
using Rank = System.Int32;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using PlayerCostMoneyContent = Zjcs.Official.HomeCurrencyWindowsUI.PlayerCostMoneyContent;
using AwardData = Zjcs.Official.HomeAwardUI.AwardData;
using PlayerMergeGemRequest = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRequest;
using PlayerAwardMsg = Zjcs.Official.HomeGemMergeUI.HomeGemMergeAward;
using PlayerItemDataWrap = Zjcs.Official.HomeGemMergeUI.HomeGemMergeStack;
using Player = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeEquipmentPlayer;
using PlayerEquip = System.Object;
using GemMergeInfoParser = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeCatalog;
using NavigateResult = Zjcs.Official.HomeGemMergeUI.HomeGemMergeNavigateResult;
namespace Zjcs.Official.HomeGemMergeUI {

public class GemMergePanelListPanel : UIBase, LoopScrollDataSource
{
    private IHomeGemMergeViewServices services;
    private IHomeGemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original gem merge controls before activation.");
    public void Configure(IHomeGemMergeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original gem merge controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public LoopVerticalScrollRect myScrollRect;

	public UnityEvent<GemMergePanelListPanelItem, bool, int> OnSelectItem = new UnityEvent<GemMergePanelListPanelItem, bool, int>();

	public UnityEvent OnClearSelectItem = new UnityEvent();

	[NonSerialized]
	public List<int> SelectedItems = new List<int>();

	[NonSerialized]
	public Dictionary<int, int> SelectedItemsDic = new Dictionary<int, int>();

	private Action<GemMergePanelListPanelItem, bool> mSelectItem;

	private List<NonStackableGemData> mFilfterGems = new List<NonStackableGemData>();

	private int mFilterRank = -1;

	private bool mIsHighRank;

	private const int kMaxGemCount = 3;


	public void Awake()
	{
		myScrollRect.dataSource = this;
	}

	public void Init(int filterRank = -1, bool isHighRank = false)
	{
		InitWrapper(() =>
		{
			mFilterRank = filterRank;
			mIsHighRank = isHighRank;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.OnRefreshGemList.AddListener(Instance_OnRefreshGemList);
		if (mSelectItem == null)
		{
			mSelectItem = SelectItem;
		}
		RefreshList();
	}

	protected override void OnDisableAndInited()
	{
		Services.OnRefreshGemList.RemoveListener(Instance_OnRefreshGemList);
		ClearAllSelectedGem();
		base.OnDisableAndInited();
	}

	private void Instance_OnRefreshGemList()
	{
		RefreshList();
	}

	private void RefreshList()
	{
		mFilfterGems.Clear();
		mFilfterGems = Services.GetSortedGemListByRank(mFilterRank);
		ClearAllSelectedGem();
		OnClearSelectItem.Invoke();
		myScrollRect.totalCount = mFilfterGems.Count;
		myScrollRect.RefillCells();
	}

	public void ProvideData(Transform transform, int idx)
	{
		((Component)transform).GetComponent<GemMergePanelListPanelItem>().Init(mFilfterGems[idx], SelectedItems, mSelectItem, mIsHighRank);
	}

	public void SelectItem(GemMergePanelListPanelItem item, bool selected)
	{
		DoSelectItem(item, selected);
	}

	private void DoSelectItem(GemMergePanelListPanelItem item, bool selected)
	{
		int num;
		if (selected)
		{
			num = SelectGem(item.myItemData.Index);
		}
		else
		{
			num = UnSelectedGem(item.myItemData.Index);
			if (num == 0 && mIsHighRank)
			{
				ClearAllSelectedGem();
			}
		}
		myScrollRect.RefreshCells();
		OnSelectItem?.Invoke(item, selected, num);
	}

	private int UnSelectedGem(int gemIndex)
	{
		for (int i = 0; i < 3; i++)
		{
			if (SelectedItemsDic.TryGetValue(i, out var value) && value == gemIndex)
			{
				SelectedItemsDic.Remove(i);
				SelectedItems.Remove(gemIndex);
				return i;
			}
		}
		Services.ReportError("GemMergePanelListPanel Cant UnSelectGem");
		return -1;
	}

	public bool TryAutoSelect(int gemIndex)
	{
		if (SelectedItems.Contains(gemIndex))
		{
			return false;
		}
		int num = SelectGem(gemIndex);
		if (num < 0)
		{
			return false;
		}
		myScrollRect.RefreshCells();
		OnSelectItem?.Invoke((GemMergePanelListPanelItem)null, true, num);
		return true;
	}

	private int SelectGem(int gemIndex)
	{
		for (int i = 0; i < 3; i++)
		{
			if (!SelectedItemsDic.TryGetValue(i, out var _))
			{
				SelectedItemsDic[i] = gemIndex;
				SelectedItems.Add(gemIndex);
				return i;
			}
		}
		Services.ReportError("GemMergePanelListPanel Cant SelectGem");
		return -1;
	}

	private void ClearAllSelectedGem()
	{
		SelectedItems.Clear();
		SelectedItemsDic.Clear();
	}

	public GemMergePanelListPanel()
	{
	}
}
}
