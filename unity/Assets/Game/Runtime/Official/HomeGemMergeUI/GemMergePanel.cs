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

public class GemMergePanel : MonoBehaviour, IWindowOperator
{
    private IHomeGemMergePanelServices services;
    private IHomeGemMergePanelServices Services => services ?? throw new InvalidOperationException("Bind original gem merge controls before activation.");
    public void Configure(IHomeGemMergePanelServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original gem merge controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public enum PanelState
	{
		Normal,
		HighRankGo,
		MaxLevelLimit
	}

	private class GemCountRecord
	{
		public long UnlaidCount;

		public long InlaidCount;
	}

	public GemMergePanelListPanel ListPanel;

	public PlayerCostMoneyContent MergeBtn;

	public PlayerCostMoneyContent MergeAllBtn;

	public Button GoNpcButton1;

	public Button GoNpcButton2;

	public GemMergePanelCenterItem TargetItem;

	public List<GemMergePanelCenterItem> SourceItems;

	public MultiLanguageText HighRankLimitDesc;

	public WorldStateSwitcher<int> StateSwitcher;

	public WorldStateSwitcher<bool> IsCanGoInlaySwitcher;

	public WorldStateSwitcher<PanelState> PanelStateSwitcher;

	private List<AwardData> mAwardData;



	public GameObject Operator => ((Component)this).gameObject;

	private void Awake()
	{
		ListPanel.OnSelectItem.AddListener((UnityAction<GemMergePanelListPanelItem, bool, int>)((GemMergePanelListPanelItem item, bool selected, int opIndex) =>
		{
			RefreshUI();
		}));
		ListPanel.OnClearSelectItem.AddListener((UnityAction)RefreshUI);
		((UnityEvent)GoNpcButton1.onClick).AddListener((UnityAction)OnNpcGoBtnClick);
		((UnityEvent)GoNpcButton2.onClick).AddListener((UnityAction)OnNpcGoBtnClick);
		MergeBtn.SetItemEnoughHandler(OnMergeBtnClick);
		MergeAllBtn.SetItemEnoughHandler(OnMergeAllBtnClick);
		HighRankLimitDesc.Format(Services.HighRankGemMinRank);
	}

	private void OnEnable()
	{
		ListPanel.Init();
		RefreshCenterUI();
		RefreshMoneyContent();
		bool flag = Services.MergeAllLimited;
		((Component)MergeAllBtn).gameObject.SetActive(!flag);
		IsCanGoInlaySwitcher.SetState(Services.CanJumpEquipmentInlay);
		Services.RegisterAwardHandler(HandleAward);
	}

	private void OnDisable()
	{
		if (Services.AwardManagerAvailable)
		{
			Services.RemoveAwardHandler(HandleAward);
		}
	}

	private bool HandleAward(PlayerAwardMsg msg)
	{
		if (!msg.IsGemMerge)
		{
			return false;
		}
		mAwardData = msg.DataList;
		Services.SortAwards(mAwardData);
		return true;
	}

	private void OnMergeAllBtnClick()
	{
		if (Services.GemCount == 0)
		{
			return;
		}
		Services.MergeAll(() =>
        {
            StateSwitcher.SetState(0);
            Services.ShowAwards(mAwardData, false, icon => icon.SetBottomName().SetClickPopupInfoDialog().HideText());
        });
	}

	private void OnMergeBtnClick()
	{
		if (ListPanel.SelectedItems.Count == 0)
		{
			Services.ShowError(1135);
			return;
		}
		NonStackableGemData gemDataByIndex = Services.GetGemDataByIndex(ListPanel.SelectedItems[0]);
		GemPartInfo gemPartInfo = gemDataByIndex.Info.PartInfo as GemPartInfo;
		GemMergeInfo gemMergeInfo = Services.GetMergeRule(gemPartInfo.ItemInfo.Rank + 1);
		if (ListPanel.SelectedItems.Count < gemMergeInfo.AllRequireCount)
		{
			Services.ShowError(1135);
			return;
		}
		List<int> list = new List<int>();
		for (int i = 0; i < ListPanel.SelectedItems.Count; i++)
		{
			NonStackableGemData gemDataByIndex2 = Services.GetGemDataByIndex(ListPanel.SelectedItems[i]);
			list.Add(gemDataByIndex2.ClassId);
		}
		PlayerMergeGemRequest req = new PlayerMergeGemRequest
		{
			GemClassIds = list,
			MainGemData = gemDataByIndex
		};
		Services.Merge(req, () =>
        {
            StateSwitcher.SetState(0);
            Services.ShowAwards(mAwardData, true, icon => {
                icon.SetBottomName().SetClickPopupInfoDialog().HideText();
                icon.ShowInlaid(req.MainGemData.EquipPos, req.MainGemData.IsEquiped);
            });
        });
	}

	private void RefreshUI()
	{
		RefreshCenterUI();
		RefreshMoneyContent();
	}

	private void RefreshMoneyContent()
	{
		int moneyId = Services.MoneyId;
		if (ListPanel.SelectedItems.Count == 0)
		{
			MergeBtn.Init(moneyId, 0L);
		}
		else
		{
			GemPartInfo gemPartInfo = Services.GetGemDataByIndex(ListPanel.SelectedItems[0]).Info.PartInfo as GemPartInfo;
			GemMergeInfo gemMergeInfo = Services.GetMergeRule(gemPartInfo.ItemInfo.Rank + 1);
			MergeBtn.Init(moneyId, gemMergeInfo.CostMoney);
		}
		if (Services.MergeAllLimited)
		{
			((Component)MergeAllBtn).gameObject.SetActive(false);
		}
		else
		{
			MergeAllBtn.Init(moneyId, CalcMergeAllGemCost());
		}
	}

	public void RefreshCenterUI()
	{
		if (ListPanel.SelectedItems.Count == 0)
		{
			PanelStateSwitcher.SetState(PanelState.Normal);
			StateSwitcher.SetState(0);
			return;
		}
		NonStackableGemData gemDataByIndex = Services.GetGemDataByIndex(ListPanel.SelectedItems[0]);
		GemPartInfo gemPartInfo = gemDataByIndex.Info.PartInfo as GemPartInfo;
		int num = gemPartInfo.ItemInfo.Rank + 1;
		GemMergeInfo gemMergeInfo = Services.GetMergeRule(num);
		bool isEquiped = gemDataByIndex.IsEquiped;
		EquipPos equipPos = gemDataByIndex.EquipPos;
		if (Services.IsMaxGemRank(gemPartInfo.ItemInfo))
		{
			ShowHighRankGem(gemDataByIndex);
			PanelStateSwitcher.SetState(PanelState.MaxLevelLimit);
		}
		else if (num >= Services.HighRankGemMinRank)
		{
			ShowHighRankGem(gemDataByIndex);
			PanelStateSwitcher.SetState(PanelState.HighRankGo);
		}
		else
		{
			if (gemMergeInfo == null)
			{
				return;
			}
			PanelStateSwitcher.SetState(PanelState.Normal);
			StateSwitcher.SetState(gemMergeInfo.AllRequireCount);
			int num2 = 0;
			foreach (GemMergePanelCenterItem sourceItem in SourceItems)
			{
				if (num2 >= gemMergeInfo.AllRequireCount)
				{
					break;
				}
				if (((Component)sourceItem).gameObject.activeSelf)
				{
					if (ListPanel.SelectedItemsDic.TryGetValue(num2, out var value))
					{
						sourceItem.Init(value, num2 == 0);
					}
					else
					{
						sourceItem.InitPreview(gemPartInfo.GemType, gemPartInfo.Rank, gemPartInfo.ItemInfo.Rank);
					}
					num2++;
				}
			}
			TargetItem.InitPreview(gemPartInfo.GemType, gemPartInfo.Rank, gemPartInfo.ItemInfo.Rank + 1).ShowInlaid(equipPos, isEquiped).SetBottomName();
			bool state = gemMergeInfo.AllRequireCount <= ListPanel.SelectedItems.Count;
			TargetItem.SetState(state);
			TargetItem.MyItemIcon.SetClickPopupInfoDialog();
		}
	}

	private void ShowHighRankGem(NonStackableGemData targetItemData)
	{
		GemPartInfo gemPartInfo = targetItemData.Info.PartInfo as GemPartInfo;
		int key = gemPartInfo.ItemInfo.Rank + 1;
		Services.GetMergeRule(key);
		bool isEquiped = targetItemData.IsEquiped;
		EquipPos equipPos = targetItemData.EquipPos;
		StateSwitcher.SetState(2);
		TargetItem.InitPreview(gemPartInfo.GemType, gemPartInfo.Rank, gemPartInfo.ItemInfo.Rank).ShowInlaid(equipPos, isEquiped).SetBottomName();
		TargetItem.SetState(isActivation: false);
	}

	private long CalcMergeAllGemCost()
	{
		IReadOnlyCollection<PlayerItemDataWrap> readOnlyCollection = Services.Player.FindGemItems();
		Dictionary<GemType, Dictionary<Rank, List<GemCountRecord>>> dictionary = new Dictionary<GemType, Dictionary<Rank, List<GemCountRecord>>>();
		GemMergeInfoParser gemMergeInfoParser = Services.Catalog;
		foreach (PlayerItemDataWrap item in readOnlyCollection)
		{
			GemPartInfo gemPartInfo = item.Info.PartInfo as GemPartInfo;
			if (gemMergeInfoParser.Get(gemPartInfo.ItemInfo.Rank + 1) == null)
			{
				continue;
			}
			if (!dictionary.TryGetValue(gemPartInfo.GemType, out var value))
			{
				value = new Dictionary<Rank, List<GemCountRecord>>();
				dictionary.Add(gemPartInfo.GemType, value);
			}
			if (!value.TryGetValue(gemPartInfo.Rank, out var value2))
			{
				value2 = new List<GemCountRecord>(gemMergeInfoParser.MaxRank + 1);
				for (int i = 0; i < gemMergeInfoParser.MaxRank + 1; i++)
				{
					value2.Add(new GemCountRecord());
				}
				value.Add(gemPartInfo.Rank, value2);
			}
			value2[gemPartInfo.ItemInfo.Rank].UnlaidCount += item.Count;
		}
		Player mainPlayer = Services.Player;
		foreach (KeyValuePair<EquipPos, PlayerEquip> item2 in mainPlayer.EquipManager)
		{
			foreach (KeyValuePair<int, int> inaidGemDatum in mainPlayer.GetInaidGemData(item2.Value))
			{
				int value3 = inaidGemDatum.Value;
				if (Services.GetGemPartInfo(value3) == null)
				{
					continue;
				}
				ItemInfo itemInfo = Services.GetItemInfo(value3);
				GemPartInfo gemPartInfo2 = Services.GetGemPartInfo(value3);
				if (!dictionary.TryGetValue(gemPartInfo2.GemType, out var value4))
				{
					value4 = new Dictionary<Rank, List<GemCountRecord>>();
					dictionary.Add(gemPartInfo2.GemType, value4);
				}
				if (!value4.TryGetValue(gemPartInfo2.Rank, out var value5))
				{
					value5 = new List<GemCountRecord>(gemMergeInfoParser.MaxRank + 1);
					for (int j = 0; j < gemMergeInfoParser.MaxRank + 1; j++)
					{
						value5.Add(new GemCountRecord());
					}
					value4.Add(gemPartInfo2.Rank, value5);
				}
				value5[itemInfo.Rank].InlaidCount++;
			}
		}
		long num = 0L;
		foreach (KeyValuePair<GemType, Dictionary<Rank, List<GemCountRecord>>> item3 in dictionary)
		{
			_ = item3.Key;
			foreach (KeyValuePair<Rank, List<GemCountRecord>> item4 in item3.Value)
			{
				List<GemCountRecord> value6 = item4.Value;
				for (int k = 0; k < item4.Value.Count; k++)
				{
					GemMergeInfo gemMergeInfo = gemMergeInfoParser.Get(k + 1);
					if (gemMergeInfo != null && k < Services.LowRankGemRankLimit)
					{
						long num2 = Math.Min(value6[k].InlaidCount, value6[k].UnlaidCount / (gemMergeInfo.AllRequireCount - 1));
						value6[k].InlaidCount -= num2;
						value6[k].UnlaidCount -= num2 * (gemMergeInfo.AllRequireCount - 1);
						long num3 = value6[k].UnlaidCount / gemMergeInfo.AllRequireCount;
						value6[k].UnlaidCount -= num3 * gemMergeInfo.AllRequireCount;
						if (k < gemMergeInfoParser.MaxRank)
						{
							value6[k + 1].InlaidCount += num2;
							value6[k + 1].UnlaidCount += num3;
						}
						num += (num2 + num3) * gemMergeInfo.CostMoney;
					}
				}
			}
		}
		return num;
	}

	private void OnNpcGoBtnClick()
    {
        int map = Services.FurnaceMapClassId;
        int entityClass = Services.FurnaceEntityClassId;
        var entities = Services.GetFurnaceEntityIds(map, entityClass).ToList();
        _ = Services.Player;
        if (entities.Count == 0) Services.ReportError("没有配置宝石熔炉NPC");
        else Services.Navigate(map, entities[0], NavigateCallBack);
    }

	private void NavigateCallBack(NavigateResult ret)
	{
		if (!ret.IsSuccess && Services.IsValidNavigationTip(ret.TipMsg))
		{
			Services.BroadcastNavigationTip(ret.TipMsg);
		}
	}
}
}
