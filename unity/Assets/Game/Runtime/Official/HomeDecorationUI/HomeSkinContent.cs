// Original decoration content rules; explicit player/parser services.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Cysharp.Threading.Tasks;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;
using Object = UnityEngine.Object;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using AwardSourceData = System.Object;
using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;
using FurnitureSkinInfo = Zjcs.Official.HomeDecorationUI.HomeDecorationSkinInfo<Zjcs.Official.HomeUI.EFurniture>;
using HomeThemeSkinInfo = Zjcs.Official.HomeDecorationUI.HomeDecorationSkinInfo<Zjcs.Official.HomeEntityCreation.HomeThemeType>;
using HomeEnvironmentSkinInfo = Zjcs.Official.HomeDecorationUI.HomeDecorationSkinInfo<Zjcs.Official.HomeEntityCreation.HomeEnvironmentType>;
namespace Zjcs.Official.HomeDecorationUI
{

public abstract class HomeSkinContent<TEnum, TTabItem> : UIBase, LoopScrollDataSource, IHomeSkinContent where TEnum : Enum where TTabItem : HomeSkinSubTabItem<TEnum>
{


	public TTabItem SubTabItem;

	public ToggleGroup ToggleGroup;

	[SerializeField]
	private ScrollRect mScrollRect;

	public Transform SubTabItemSlot;

	public LoopScrollRect HomeSkinItemScrollRect;

	private HomeViewController mHomeViewController;

	private GameObjectPool<TTabItem> mSubTabItemPool;

	private List<TTabItem> mSubTabItemList = new List<TTabItem>();

	private readonly HashSet<TEnum> mPreviewTypes = new HashSet<TEnum>();


	private SortedDictionary<TEnum, List<HomeSkinItemInfo>> mItemSkinDict;

	private SortedDictionary<TEnum, HomeSkinItemInfo> mSelectDict;

	private ItemType mItemType;

	private TEnum mSelectType;

	private ItemInfo mPreviewItem;

	private bool mIsInitPreview;

	public HomeViewControlConfig ViewConfig { protected get; set; }

	public IHomeDecorationContentServices Services { protected get; set; }

	private HomeViewController HomeViewController
	{
		get
		{
			if ((Object)(object)mHomeViewController == (Object)null)
			{
				mHomeViewController = ((Component)this).GetComponentInParent<HomeViewController>();
			}
			return mHomeViewController;
		}
	}

	private GameObjectPool<TTabItem> SubTabItemPool => mSubTabItemPool ?? (mSubTabItemPool = new GameObjectPool<TTabItem>(((Component)this).transform, SubTabItemSlot, SubTabItem));

	protected virtual void Awake()
	{
		mItemSkinDict = new SortedDictionary<TEnum, List<HomeSkinItemInfo>>(GetComparer());
		mSelectDict = new SortedDictionary<TEnum, HomeSkinItemInfo>(GetComparer());
	}

	public void Init(ItemType itemType, int previewItemId)
	{
		InitWrapper(() =>
		{
			mItemType = itemType;
			if (!mIsInitPreview)
			{
				ItemInfo itemInfo = Services.GetItemInfo(previewItemId);
				if (itemInfo != null && Services.GetItemType(itemInfo) == mItemType)
				{
					mPreviewItem = itemInfo;
				}
			}
		});
	}

	public void Close()
	{
		mPreviewItem = null;
		mIsInitPreview = false;
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.MainPlayer.OnItemCountUpdate += OnItemUpdate;
		RefreshSubItems();
		RefreshSkinItems();
		FocusItem();
	}

	protected override void OnDisableAndInited()
	{
		if (Services.MainPlayer != null)
		{
			Services.MainPlayer.OnItemCountUpdate -= OnItemUpdate;
		}
		ResetPreviewSkinItems();
		mSelectDict.Clear();
		ResetInitState();
		base.OnDisableAndInited();
	}

	private void OnItemUpdate(PlayerItemDataWrap data, long count, AwardSourceData awardSourceData)
	{
		if (Services.GetItemType(data.Info) == mItemType)
		{
			RefreshSubItems(isKeepSelect: true);
			RefreshSkinItems();
		}
	}

	private void OnSelectTabItem(TEnum enumType)
	{
		if (!EqualityComparer<TEnum>.Default.Equals(mSelectType, enumType))
		{
			mSelectType = enumType;
			RefreshSkinItems();
			FocusItem();
		}
	}

	private void RefreshSubItems(bool isKeepSelect = false)
	{
		UpdateSkinItemData(mItemSkinDict, mPreviewItem);
		UpdateSelectData(isKeepSelect);
		SubTabItemPool.RecycleMany(mSubTabItemList, mItemSkinDict.Count);
		int num = 0;
		int index = 0;
		foreach (TEnum key in mItemSkinDict.Keys)
		{
			bool flag = EqualityComparer<TEnum>.Default.Equals(mSelectType, key);
			if (flag)
			{
				index = num;
			}
			mSubTabItemList[num++].Init(key, ToggleGroup, flag, OnSelectTabItem);
		}
		Transform transform = ((Component)mSubTabItemList[index]).transform;
		RectTransform rectTransform = (RectTransform)(object)((transform is RectTransform) ? transform : null);
		UniTaskExtensions.Forget(SafeScrollToItem(rectTransform));
	}

	private async UniTask SafeScrollToItem(RectTransform rectTransform)
	{
		await UniTask.Yield((PlayerLoopTiming)12);
		HomeDecorationScrollRectUtil.ScrollToItem(mScrollRect, rectTransform);
	}

	private void UpdateSelectData(bool isKeepSelect = false)
	{
		TEnum val = default;
		List<HomeSkinItemInfo> list = default;
		foreach (KeyValuePair<TEnum, List<HomeSkinItemInfo>> item in mItemSkinDict)
		{
			item.Deconstruct(out val, out list);
			TEnum val2 = val;
			List<HomeSkinItemInfo> list2 = list;
			if (mSelectDict.ContainsKey(val2))
			{
				continue;
			}
			int equipId = GetEquipItemId(val2);
			int num = list2.FindIndex((HomeSkinItemInfo item) => item.IsPreview);
			if (num >= 0)
			{
				HomeSkinItemInfo value = list2[num];
				mSelectDict.Add(val2, value);
				if (value.ItemInfo.ClassId != equipId)
				{
					PreviewSkinItem(val2, value.ItemInfo.ClassId);
				}
			}
			else
			{
				HomeSkinItemInfo value2 = list2.Find((HomeSkinItemInfo item) => item.ItemInfo.ClassId == equipId);
				mSelectDict.Add(val2, value2);
			}
		}
		if (!isKeepSelect)
		{
			mSelectType = mItemSkinDict.Keys.First();
		}
		if (mPreviewItem != null && !mIsInitPreview)
		{
			mIsInitPreview = true;
			TEnum itemSubType = GetItemSubType(mPreviewItem.ClassId);
			if (mItemSkinDict.ContainsKey(itemSubType))
			{
				mSelectType = itemSubType;
			}
		}
	}

	private void RefreshSkinItems()
	{
		List<HomeSkinItemInfo> list = mItemSkinDict[mSelectType];
		int startItem = 0;
		if (mSelectDict.TryGetValue(mSelectType, out var selectItem))
		{
			startItem = Math.Max(0, list.FindIndex((HomeSkinItemInfo item) => item == selectItem));
		}
		HomeSkinItemScrollRect.totalCount = list.Count;
		HomeSkinItemScrollRect.dataSource = this;
		HomeSkinItemScrollRect.RefillCells(startItem);
	}

	public void ProvideData(Transform trans, int idx)
	{
		HomeSkinItem component = ((Component)trans).GetComponent<HomeSkinItem>();
		HomeSkinItemInfo homeSkinItemInfo = mItemSkinDict[mSelectType][idx];
		bool flag = GetEquipItemId(mSelectType) == homeSkinItemInfo.ItemInfo.ClassId;
		component.Init(isSelect: mSelectDict.TryGetValue(mSelectType, out var value) ? (value == homeSkinItemInfo) : flag, info: homeSkinItemInfo, isEquip: flag, canSelect: OnCanSelectSkinItem, onSelect: OnSelectSkinItem);
	}

	private void FocusItem()
	{
		if (TryGetFocusData(mSelectType, out var pos, out var viewSize, out var duration))
		{
			HomeViewController.FocusToTarget(pos, viewSize, duration);
		}
	}

	protected virtual bool OnCanSelectSkinItem(HomeSkinItemInfo info)
	{
		return true;
	}

	private void OnSelectSkinItem(HomeSkinItemInfo itemInfo)
	{
		if (itemInfo.IsPreview || GetEquipItemId(mSelectType) == itemInfo.ItemInfo.ClassId)
		{
			mSelectDict[mSelectType] = itemInfo;
			PreviewSkinItem(mSelectType, itemInfo.ItemInfo.ClassId);
			HomeSkinItemScrollRect.RefreshCells();
		}
		else
		{
			EquipItem(itemInfo.ItemInfo.ClassId, () =>
			{
				mSelectDict[mSelectType] = itemInfo;
				HomeSkinItemScrollRect.RefreshCells();
			});
		}
	}

	private void ResetPreviewSkinItems()
	{
		foreach (TEnum mPreviewType in mPreviewTypes)
		{
			Services.PublishPreview(new HomeSkinPreviewData
			{
				ItemId = GetEquipItemId(mPreviewType),
				IsReset = true
			});
		}
		mPreviewTypes.Clear();
	}

	private void PreviewSkinItem(TEnum type, int itemId)
	{
		mPreviewTypes.Add(type);
		Services.PublishPreview(new HomeSkinPreviewData
		{
			ItemId = itemId,
			IsReset = false
		});
	}

	protected abstract IComparer<TEnum> GetComparer();

	protected abstract void UpdateSkinItemData(SortedDictionary<TEnum, List<HomeSkinItemInfo>> dict, ItemInfo previewItem);

	protected abstract int GetEquipItemId(TEnum select);

	protected abstract void EquipItem(int itemId, Action onSuccess);

	protected abstract TEnum GetItemSubType(int itemId);

	protected abstract bool TryGetFocusData(TEnum select, out Vector3 pos, out float viewSize, out float duration);
}

}
