// Original element page; recovered original UniTask method and composed original list operations.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
using PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;
namespace Zjcs.Official.TreasurePanelUI
{
using System;
using System.Collections.Generic;

using System.Linq;


using System.Threading;

using Cysharp.Threading.Tasks;







using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class TreasureElementTab : ITreasureTab, IShowMultiLayerSourceOperation, ITreasureElementTabActor
{
    private ITreasureElementTabServices elementServices;
    private TreasureElementList elementList;
    private ITreasureElementTabServices ElementServices=>elementServices??throw new InvalidOperationException("Bind the original element page before activation.");
    public void ConfigureElement(ITreasureElementTabServices value)
    {elementServices=value??throw new ArgumentNullException(nameof(value));elementList=new TreasureElementList(value.List);}

	private enum FastOperationType
	{
		None,
		FastActive,
		FastPromotion
	}

	public MultiLayerItemPanel MultiLayerItemPanel;

	[SerializeField]
	private WorldMultiLanguageText mOwnCountText;

	[SerializeField]
	private WorldMultiLanguageText mTotalCountText;

	[SerializeField]
	private Image mElementAddIcon;

	[SerializeField]
	private WorldMultiLanguageText mElementAddValue;

	[SerializeField]
	private Image mElementReduceIcon;

	[SerializeField]
	private WorldMultiLanguageText mElementReduceValue;

	[SerializeField]
	private Button mGotoBtn;

	[SerializeField]
	private Button mFastActiveBtn;

	[SerializeField]
	private Button mFastPromotionBtn;

	[SerializeField]
	private GameObject mEmptyTip;

	[SerializeField]
	private WorldStateSwitcher<FastOperationType> mFastOperationStates;

	[SerializeField]
	private LoopVerticalScrollRectMulti mScrollRect;

	[SerializeField]
	private Button mJumpToTargetItemBtn;

	[SerializeField]
	private List<TreasureRedDotEnum> mPriorityShowTipTypes;

	[SerializeField]
	private WorldStateSwitcher<TreasureRedDotEnum> mJumpShowTipStates;

	[SerializeField]
	private float mJumpToTipTime = 1f;

	private TreasureRedDotEnum mTipType = TreasureRedDotEnum.None;

	private CancellationTokenSource mJumpCts;

	private ProfessionResourceOperationBag mDisposable;

	private ElementType mCurrentElementType;

	private bool mInited;

	private TreasureSortType mDefaultSortType;

	private TreasureSortType mSortType;

	private bool mIsReverse;


	private List<TreasureRedDotEnum> mActiveTypeList = new List<TreasureRedDotEnum> { TreasureRedDotEnum.Active };

	private List<TreasureRedDotEnum> mUpgradeTypeList = new List<TreasureRedDotEnum> { TreasureRedDotEnum.Upgrade };



	private bool IsEmpty => MultiLayerItemPanel.DataSourceList.Count <= 0;

	protected void Awake()
	{







		mDisposable = new ProfessionResourceOperationBag();
		((UnityEvent)mGotoBtn.onClick).AddListener((UnityAction)OnGotoBtnClick);
		((UnityEvent)mFastActiveBtn.onClick).AddListener((UnityAction)OnFastActive);
		((UnityEvent)mFastPromotionBtn.onClick).AddListener((UnityAction)OnFastPromotion);
	}

	protected void OnDestroy()
	{






		mDisposable.Dispose();
		((UnityEvent)mGotoBtn.onClick).RemoveListener((UnityAction)OnGotoBtnClick);
		((UnityEvent)mFastActiveBtn.onClick).RemoveListener((UnityAction)OnFastActive);
		((UnityEvent)mFastPromotionBtn.onClick).RemoveListener((UnityAction)OnFastPromotion);
		MultiLayerItemPanel.OnFillItemCompleted = null;
	}

	private void OnEnable()
	{


		MultiLayerItemPanel.FilterSortPanel.OnSortOptionChanged += OnSortTypeChanged;
		MultiLayerItemPanel.FilterSortPanel.OnFilterOptionChanged += OnFilterOptionChanged;
		((UnityEvent)mJumpToTargetItemBtn.onClick).AddListener((UnityAction)JumpToTarget);
		((UnityEvent<Vector2>)mScrollRect.onValueChanged).AddListener((UnityAction<Vector2>)OnScrollRectValueChanged);
		ElementServices.Icons.OnTreasureRefresh += MainPlayer_OnTreasureRefresh;
		ElementServices.OnTreasureActive += MainPlayer_OnTreasureActive;
		ElementServices.OnTreasurePiecesRefresh += MainPlayer_OnTreasurePiecesRefresh;
		ElementServices.OnSetupTreasureSlot += MainPlayer_OnSetupTreasureSlot;
	}

	protected override void OnDisable()
	{


		mInited = false;
		MultiLayerItemPanel.FilterSortPanel.OnSortOptionChanged -= OnSortTypeChanged;
		MultiLayerItemPanel.FilterSortPanel.OnFilterOptionChanged -= OnFilterOptionChanged;
		((UnityEvent)mJumpToTargetItemBtn.onClick).RemoveListener((UnityAction)JumpToTarget);
		((UnityEvent<Vector2>)mScrollRect.onValueChanged).RemoveListener((UnityAction<Vector2>)OnScrollRectValueChanged);
		if (ElementServices.Icons.PlayerAvailable)
		{
			ElementServices.Icons.OnTreasureRefresh -= MainPlayer_OnTreasureRefresh;
			ElementServices.OnTreasureActive -= MainPlayer_OnTreasureActive;
			ElementServices.OnTreasurePiecesRefresh -= MainPlayer_OnTreasurePiecesRefresh;
			ElementServices.OnSetupTreasureSlot -= MainPlayer_OnSetupTreasureSlot;
		}
		ClearCancelTokenSource();
		base.OnDisable();
	}

	

	private void OnScrollRectValueChanged(Vector2 _)
	{
		CheckShowJumpToTip();
	}

	private void ClearCancelTokenSource()
	{
		if (mJumpCts != null)
		{
			mJumpCts.Cancel();
			mJumpCts.Dispose();
			mJumpCts = null;
		}
	}

	private void JumpToTarget()
	{


		int num = FindShowTipItemId();
		if (num >= 0)
		{
			ClearCancelTokenSource();
			mJumpCts = new CancellationTokenSource();
			mScrollRect.ScrollToCellWithinTime(num, mJumpToTipTime);
			UniTaskVoid val = OnJumpToTargetEnd(mJumpCts.Token);
			val.Forget();
		}
	}

	private async UniTaskVoid OnJumpToTargetEnd(CancellationToken token)
    {
        await UniTask.Delay((int)(mJumpToTipTime * 1000f), false, (PlayerLoopTiming)8, token, false);
        CheckShowJumpToTip();
    }

	private int FindShowTipItemId()
	{
		if (mScrollRect.totalCount <= 0)
		{
			return -1;
		}
		int num = mScrollRect.GetLastItem(out var _);
		mTipType = TreasureRedDotEnum.None;
		int num2 = -1;
		for (int num3 = num; num3 >= 0; num3--)
		{
			MultiLayerItemInfo itemLayerInfoByIndex = MultiLayerItemPanel.GetItemLayerInfoByIndex(num3);
			if (itemLayerInfoByIndex != null && itemLayerInfoByIndex is SetMultiLayerItemInfo)
			{
				RectTransform component = mScrollRect.GetItemByIndex(num3).GetComponent<RectTransform>();
				if (WorldRectTransformUtils.IntersectsAABB(mScrollRect.viewport, component))
				{
					num = num3 + 1;
					break;
				}
			}
		}
		for (int i = num; i < mScrollRect.totalCount; i++)
		{
			MultiLayerItemInfo itemLayerInfoByIndex2 = MultiLayerItemPanel.GetItemLayerInfoByIndex(i);
			if (itemLayerInfoByIndex2 == null || !(itemLayerInfoByIndex2 is SetMultiLayerItemInfo setMultiLayerItemInfo))
			{
				continue;
			}
			foreach (int itemId in setMultiLayerItemInfo.ItemIds)
			{
				IProfessionItemData itemById = ElementServices.Icons.GetItemById(itemId);
				if (itemById == null)
				{
					continue;
				}
				TreasureRedDotEnum tipType = TreasureRedDotEnum.None;
				int num4 = -1;
				if (ElementServices.List.GetItemType(itemById.Info.ClassId) == 306)
				{
					if (ElementServices.CanMergeTreasure(ElementServices.List.GetTreasureIdByPieceId(itemId)) == 0)
					{
						tipType = TreasureRedDotEnum.Merge;
						num4 = i;
					}
				}
				else if (ElementServices.List.GetItemType(itemById.Info.ClassId) == 305 && ElementServices.TreasureRedDot(itemById, mPriorityShowTipTypes, out tipType, ElementServices.AutoMergeWhenLevelUp, ElementServices.AwakeAutoMergeEnable))
				{
					num4 = i;
				}
				if ((mTipType == TreasureRedDotEnum.None && num2 < 0) || CompareTipPriority(mTipType, tipType))
				{
					mTipType = tipType;
					num2 = num4;
				}
			}
		}
		return num2;
	}

	private bool CompareTipPriority(TreasureRedDotEnum current, TreasureRedDotEnum target)
	{
		int num = mPriorityShowTipTypes.IndexOf(current);
		int num2 = mPriorityShowTipTypes.IndexOf(target);
		if (num < 0)
		{
			return true;
		}
		if (num2 < 0)
		{
			return false;
		}
		return num > num2;
	}

	private void MainPlayer_OnSetupTreasureSlot()
	{
		RefreshInfo();
		RefreshMultiLayerItemPanel();
	}

	private void MainPlayer_OnTreasureActive(IProfessionItemData itemData)
	{
		RefreshMultiLayerItemPanel();
	}

	private void OnFilterOptionChanged(Dictionary<CommonFilterType, HashSet<object>> filterInfos = null)
	{
		RefreshInfo();
	}

	private void MainPlayer_OnTreasureRefresh(IProfessionItemData arg1, bool isNew)
	{
		RefreshInfo();
		if (isNew || IsEmpty)
		{
			RefreshMultiLayerItemPanel();
			return;
		}
		int classId = arg1.Info.ClassId;
		int pieceId = ElementServices.GetPieceIdByTreasureId(classId);
		int num = MultiLayerItemPanel.DataSourceList.FindIndex((ShowMultiLayerItemInfo item) => item.ItemData.Id == pieceId);
		if (num >= 0)
		{
			MultiLayerItemPanel.DataSourceList[num].ItemInfo = arg1.Info;
			MultiLayerItemPanel.DataSourceList[num].ItemData = arg1;
		}
		CheckShowJumpToTip();
	}

	private void MainPlayer_OnTreasurePiecesRefresh(IProfessionItemData arg1, bool arg2)
	{
		if (IsEmpty)
		{
			RefreshMultiLayerItemPanel();
		}
	}

	private void RefreshFastOperationBtn()
	{
		_ = ElementServices.AutoMergeWhenLevelUp;
		if (!ElementServices.IsFunctionLimit(TreasureElementFunction.TreasureFastActive) && (ElementServices.TreasureRedDot((int)mCurrentElementType, mActiveTypeList, autoMerge: false, autoMergeUpgrade: false, canUseCommonMaterial: false) || ElementServices.TreasurePieceRedDot((int)mCurrentElementType)))
		{
			mFastOperationStates.SetState(FastOperationType.FastActive);
		}
		else if (!ElementServices.IsFunctionLimit(TreasureElementFunction.TreasureFastPromotion) && ElementServices.TreasureRedDot((int)mCurrentElementType, mUpgradeTypeList, autoMerge: false, autoMergeUpgrade: false, canUseCommonMaterial: false))
		{
			mFastOperationStates.SetState(FastOperationType.FastPromotion);
		}
		else
		{
			mFastOperationStates.SetState(FastOperationType.None);
		}
	}

	private void OnFastActive() { ElementServices.FastActivate((int)mCurrentElementType); }

	private void OnFastPromotion() { ElementServices.FastPromotion((int)mCurrentElementType); }

	private void OnGotoBtnClick()
    {
        if(ElementServices.IsFunctionLimit(TreasureElementFunction.ChestGacha)){ElementServices.ShowError(1145);return;}
        if(ElementServices.SkillGachaDisabled){ElementServices.ShowError(53816);return;}
        ElementServices.OpenGacha();
    }

	protected override void ShowImpl(TreasureTabCatalog catalog)
	{
		base.ShowImpl(catalog);
		MultiLayerItemPanel.OnFillItemCompleted = CheckShowJumpToTip;
		mCurrentElementType = TreasureElementTabRules.ToElementType(catalog);
		mTitle.SetKey("treasure_format_title", ElementServices.GetElementName((int)mCurrentElementType));
		if (mInited)
		{
			RefreshMultiLayerItemPanel();
		}
		else
		{
			ShowMultiLayerItemPanel();
			mInited = true;
		}
		RefreshInfo();
	}

	private void RefreshMultiLayerItemPanel()
	{
		MultiLayerItemPanel.Refresh();
		ShowEmptyTip();
	}

	private void CheckShowJumpToTip()
	{
		bool flag = FindShowTipItemId() >= 0;
		bool activeSelf = ((Component)mJumpToTargetItemBtn).gameObject.activeSelf;
		mJumpShowTipStates.SetState(mTipType);
		if (activeSelf != flag)
		{
			((Component)mJumpToTargetItemBtn).gameObject.SetActive(flag);
		}
	}

	private void ShowMultiLayerItemPanel()
	{
		MultiLayerItemPanel.Show(this);
	}

	private void RefreshInfo()
	{
		int treasureCount = ElementServices.GetTreasureCount((int)mCurrentElementType);
		int value=ElementServices.GetOwnedTreasureCount((int)mCurrentElementType);
		mOwnCountText.SetKey("{0}", CultureNumberArg.Compact(value));
		mTotalCountText.SetKey("{0}", CultureNumberArg.Compact(treasureCount));
		(PropType addPercentProp, PropType reducePercentProp) tuple = TreasureElementTabRules.ToElementFriendPropType(mCurrentElementType);
		PropType item = tuple.addPercentProp;
		PropType item2 = tuple.reducePercentProp;
		long rawProp = ElementServices.GetRawProp((int)item);
		mElementAddValue.SetKey("{0}", new TreasureViewLanguage.PropValue((int)item, rawProp, includeUnit: false, includePropDesc: false, -1L));
		rawProp = ElementServices.GetRawProp((int)item2);
		mElementReduceValue.SetKey("{0}", new TreasureViewLanguage.PropValue((int)item2, rawProp, includeUnit: false, includePropDesc: false, -1L));
		
		Sprite result = mDisposable.Add(ElementServices.Images.LoadAsset<Sprite>("Assets/Image/"+ElementServices.GetSmallIcon((int)item))).Result;
		mElementAddIcon.sprite = result;
		mElementReduceIcon.sprite = result;
		RefreshFastOperationBtn();
		ShowEmptyTip();
	}

	protected virtual void OnSortTypeChanged(object sortType, bool isOn, bool isReverse)
	{
		if (isOn && sortType is TreasureSortType treasureSortType)
		{
			mIsReverse = isReverse;
			mSortType = treasureSortType;
			MultiLayerItemPanel.FilterSortPanel.SwitchBtnText.SetKey("TreasureSortType."+mSortType);
			RefreshContent();
		}
	}

	public void RefreshContent(Dictionary<CommonFilterType, HashSet<object>> filterInfos = null)
	{
		MultiLayerItemPanel.RefreshContent(filterInfos);
		RefreshInfo();
	}

	private void ShowEmptyTip()
	{
		int totalCount = MultiLayerItemPanel.LoopScroll.totalCount;
		if (MultiLayerItemPanel.FilterSortPanel.FilterResult.Count > 0)
		{
			mEmptyTip.SetActive(totalCount <= 0);
			return;
		}
		
		mEmptyTip.SetActive(ElementServices.GetSlotCount((int)mCurrentElementType) <= 0 && totalCount <= 0);
	}

	public List<ShowMultiLayerItemInfo> GetSources()
        {elementList.CurrentElement=(int)mCurrentElementType;return elementList.GetSources();}

	public List<ShowMultiLayerItemInfo> SortResult(List<ShowMultiLayerItemInfo> sources)
        {elementList.SortType=mSortType;elementList.IsReverse=mIsReverse;return elementList.SortResult(sources);}

	public List<ShowMultiLayerItemInfo> SelectResult(List<ShowMultiLayerItemInfo> sources,Dictionary<CommonFilterType,HashSet<object>> filterInfos)
        =>elementList.SelectResult(sources,filterInfos);

	public ShowMultiLayerItemInfoResultInfo OnRefreshContent(List<ShowMultiLayerItemInfo> sources)
        {elementList.SortType=mSortType;return elementList.OnRefreshContent(sources);}

	

	

	public void OnResetFilterSort()
        {elementList.DefaultSortType=mDefaultSortType;elementList.OnResetFilterSort();mSortType=elementList.SortType;}
}

}
