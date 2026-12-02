using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.TreasureProperties;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.ItemDetailUI;
using PlayerCostMoneyContent=Zjcs.Official.HomeCurrencyWindowsUI.PlayerCostMoneyContent;
using TreasureState=Zjcs.Official.TreasureCultivation.TreasureState;
using PropType=System.Int32;
using SubRank=System.Int32;
using Rank=System.Int32;
using Object=UnityEngine.Object;
namespace Zjcs.Official.TreasurePromoteUI {
using Zjcs.Official.TreasureDetailUI;

public sealed class TreasurePieceMergeRule
{
    public long PieceCount;
    public Dictionary<int,long> Materials;
}
public interface ITreasurePieceDialogServices : ITreasurePieceServices
{
    IProfessionItemInfo GetItemInfo(int id);
    TreasurePieceMergeRule GetMergeRule(Quality quality);
    int GetMaxStar(int id);
    long GetStarUpPiece(int id,int star);
    int MoneyId {get;}
    void MergeTreasure(int id,Action complete);
}
public class TreasurePieceDialog : UIBase, IItemDetailDialog
{
    private ITreasureDetailServices Services;
    private ITreasurePieceDialogServices Pieces;
    public void Configure(ITreasureDetailServices services, ITreasurePieceDialogServices pieces)
    {
        Services=services??throw new ArgumentNullException(nameof(services));
        Pieces=pieces??throw new ArgumentNullException(nameof(pieces));
        mTreasureProps.Configure(services);
    }

	public enum TreasurePieceStatus
	{
		None,
		Merge,
		RankUp,
		Max
	}

	[SerializeField]
	private TopBarHandler mTopBar;

	public ItemDetailDialog ItemDetailDialog;

	[Header("元素亲和")]
	[SerializeField]
	public ElementPropItem ElementPropItem;

	[SerializeField]
	private TreasureProps mTreasureProps;

	[Header("宝具碎片")]
	public WorldMultiLanguageText MergeCount;

	public Slider MergeProgress;

	public WorldMultiLanguageText UpgradeCount;

	public Slider UpgradeProgress;

	public Button TrainBtn;

	public PlayerCostMoneyContent ActivateCost;

	[SerializeField]
	private WorldStateSwitcher<TreasurePieceStatus> mStatusSwitcher;

	private Dictionary<PlayerItemType, int> mTopBarItemDict = new Dictionary<PlayerItemType, int>();

	private IProfessionItemData mItemData;

	private ITreasurePropProvider mPropProvider;

	private bool mHideBtns = true;

	private IProfessionItemInfo mItemInfo;

	protected TreasureInfo TreasureInfo;

	private long mPieceCount;

	protected void Awake()
	{
		((UnityEvent)ActivateCost.Btn.onClick).AddListener((UnityAction)OnActivateBtnClicked);
		((UnityEvent)TrainBtn.onClick).AddListener((UnityAction)OnTrainBtnClicked);
	}

	protected override void OnEnable()
	{
		base.OnEnable();
		Services.Icons.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	protected override void OnDisable()
	{
		if (Services?.Icons?.PlayerAvailable == true)
		{
			Services.Icons.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.OnDisable();
	}

	public void Init(IProfessionItemData itemData, long requireCount = 0L)
	{
		mItemData = itemData;
		Init(itemData.Id, requireCount);
	}

	public void ShowBtns()
	{
		mHideBtns = false;
		UpdateState();
	}

	public void Init(int itemId, long requireCount = 0L)
	{
		mItemInfo = Pieces.GetItemInfo(itemId);
		TreasureInfo = Services.GetTreasure(Pieces.GetTreasureIdByPieceId(itemId));
		mPropProvider = new TreasureDummyPropProvider(Services.Tables,Services.Player,Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId));
		mTopBarItemDict.Clear();
		mTopBar.UpdateCurrencyData(mTopBarItemDict);
		((Component)this).GetComponent<TreasureCanMergeRedDotItem>().Init(itemId);
		if (mItemData == null)
		{
			ItemDetailDialog.Init(itemId, requireCount);
		}
		else
		{
			ItemDetailDialog.Init(mItemData, requireCount);
		}
		RefreshTreasureInfo(itemId, Services.GetItemById(itemId)?.Count ?? 0);
	}

	private void RefreshTreasureInfo(int pieceId, long pieceCount)
	{
		mPieceCount = pieceCount;
		int treasureIdByPieceId = Pieces.GetTreasureIdByPieceId(pieceId);
		TreasureInfo self = Services.GetTreasure(treasureIdByPieceId);
		mTreasureProps.SetTreasure(treasureIdByPieceId);
		int star = mPropProvider.Star();
		int finalLevel = mPropProvider.Level();
		int hitCount = mPropProvider.GetHitCount();
		TreasureCalcPropData treasureCalcPropData = TreasureCalcPropData.CreateCalcPropDataByFinalLevelAndBaseLevel(Services.Tables,finalLevel,mPropProvider.BaseLevel());
		treasureCalcPropData.AssignBlessLevelPropDict(mPropProvider.SubRank());
		(PropType, long) elementPropInfo = Services.Properties.GetElementPropInfo(self,Services.Player, star, treasureCalcPropData, hitCount);
		ElementPropItem.Init((ProfessionPropertyType)elementPropInfo.Item1, elementPropInfo.Item2, -1L);
		UpdateState();
	}

	private void RefreshMergeView(TreasureInfo treasureInfo, long pieceCount)
	{
		TreasurePieceMergeRule treasureUpgradeInfo = Pieces.GetMergeRule(Services.GetQuality(treasureInfo.ClassId));
		MergeCount.Format(CultureNumberArg.Compact(pieceCount), CultureNumberArg.Compact(treasureUpgradeInfo.PieceCount));
		float val = 1f * (float)pieceCount / (float)treasureUpgradeInfo.PieceCount;
		MergeProgress.value = Mathf.Clamp(val, 0f, 1f);
		int moneyId = Pieces.MoneyId;
		if (treasureUpgradeInfo.Materials.TryGetValue(moneyId, out var value))
		{
			ActivateCost.Init(moneyId, value);
			mTopBarItemDict.TryAdd(PlayerItemType.Money, moneyId);
		}
		else
		{
			ActivateCost.Init(0, 0L);
		}
		mTopBar.UpdateCurrencyData(mTopBarItemDict);
	}

	private void RefreshRankUpView(TreasureInfo treasureInfo)
	{
		int star = Services.GetState(Services.GetItemById(treasureInfo.ClassId)).Star;
		if (star < Pieces.GetMaxStar(treasureInfo.ClassId))
		{
			long itemAmount = Services.GetItemAmount(mItemInfo.ClassId);
			long starUpPiece = Pieces.GetStarUpPiece(treasureInfo.ClassId, star);
			UpgradeCount.Format(CultureNumberArg.Compact(itemAmount), CultureNumberArg.Compact(starUpPiece));
			UpgradeProgress.value = Mathf.Clamp(1f * (float)itemAmount / (float)starUpPiece, 0f, 1f);
		}
	}

	private void OnActivateBtnClicked()
    {
        int treasureIdByPieceId=Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId);
        Pieces.MergeTreasure(treasureIdByPieceId,()=>Services.Close(gameObject));
    }

	private void OnTrainBtnClicked()
    {
        int treasureIdByPieceId=Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId);
        IProfessionItemData treasureItem=Services.GetItemById(treasureIdByPieceId);
        if(treasureItem==null){Services.ShowError(1109);return;}
        Services.PopupPromote(this,treasureItem,null);
    }

	private void MainPlayer_OnItemCountUpdate(IProfessionItemData itemData, long preCount, object sourceData)
	{
		if (mItemData != null && mItemData.Id == itemData.Id)
		{
			RefreshTreasureInfo(itemData.Id, itemData.Count);
		}
	}

	private TreasurePieceStatus GetCurrentStatus()
	{
		if (mHideBtns)
		{
			return TreasurePieceStatus.None;
		}
		int treasureIdByPieceId = Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId);
		IProfessionItemData itemById = Services.GetItemById(treasureIdByPieceId);
		if (itemById == null)
		{
			return TreasurePieceStatus.Merge;
		}
		int star = Services.GetState(itemById).Star;
		TreasureInfo treasureInfo = Services.GetTreasure(treasureIdByPieceId);
		if (star < Pieces.GetMaxStar(treasureInfo.ClassId))
		{
			return TreasurePieceStatus.RankUp;
		}
		return TreasurePieceStatus.Max;
	}

	public void UpdateState()
	{
		TreasurePieceStatus currentStatus = GetCurrentStatus();
		mStatusSwitcher.SetState(currentStatus);
		int treasureIdByPieceId = Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId);
		TreasureInfo treasureInfo = Services.GetTreasure(treasureIdByPieceId);
		switch (currentStatus)
		{
		case TreasurePieceStatus.Merge:
			RefreshMergeView(treasureInfo, mPieceCount);
			return;
		case TreasurePieceStatus.RankUp:
			RefreshRankUpView(treasureInfo);
			return;
		case TreasurePieceStatus.None:
		case TreasurePieceStatus.Max:
			return;
		}
		UnityEngine.Debug.LogError("Unhandled original treasure piece state: "+currentStatus);
	}
}

}
