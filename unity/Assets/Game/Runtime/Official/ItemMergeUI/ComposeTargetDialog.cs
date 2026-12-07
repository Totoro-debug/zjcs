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
public class ComposeTargetDialog : UIBase, LoopScrollMultiDataSource
{
    private IItemMergeViewServices services;
    private IItemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original merge UI services before initialization.");
    public void Configure(IItemMergeViewServices value) { services = value ?? throw new ArgumentNullException(nameof(value)); }

	public enum EMultiDataType
	{
		Title,
		Targets
	}

	public TabGroup Group;

	public GameObject ItemPrefab;

	public List<ItemType> SupportItemTypes;

	[SerializeField]
	private LoopVerticalScrollRectMulti mScroll;

	[SerializeField]
	private int mRowNum;

	[SerializeField]
	private WorldStateSwitcher<bool> mEmptyTipSwitcher;

	private Dictionary<ItemType, List<ItemInfo>> mMergeItemDict;

	private TabItem mSelectTab;

	private UnityEvent<int> mSelectCallback = new UnityEvent<int>();

	private ComposeTargetPanelListItem mSelectItem;

	private int mDefaultSelectedItemId;

	private int mDefaultSelectedIndex;

	private int mTotalCount;

	private HashSet<int> mTitleIndex;

	private List<ItemInfo> mCacheInfo;

	private List<ItemType> mVisibleItemTypes = new List<ItemType>();

	private List<ItemType> mIgnoreItemTypes = new List<ItemType>();

	private GameObjectPool<ComposeTargetPanelListItem> mPool;



	private void Awake()
	{
		mCacheInfo = new List<ItemInfo>();
		mPool = new GameObjectPool<ComposeTargetPanelListItem>(((Component)this).transform, ItemPrefab);
		mScroll.OnGetPrefabIdxByItemIdx += Scroll_OnGetPrefabIdxByIdx;
		mScroll.dataSource = this;
		((UnityEvent<TabItem, bool>)Group.OnTabItemChanged).AddListener((UnityAction<TabItem, bool>)MyGroup_onToggleChanged);
	}

	protected override void OnDestroy()
	{
		base.OnDestroy();
		((UnityEvent<TabItem, bool>)Group.OnTabItemChanged).RemoveListener((UnityAction<TabItem, bool>)MyGroup_onToggleChanged);
	}

	protected override void OnEnableAndInited()
	{
		InstantiateItems();
		HandlerIgnoreItemType();
		Group.ResetTabItem(needNotify: true);
	}

	protected override void OnDisableAndInited()
	{
		((UnityEventBase)mSelectCallback).RemoveAllListeners();
		mScroll.ClearCells();
		mSelectTab = null;
		mSelectItem = null;
	}

	public void Init(UnityAction<int> selectCallback, int defaultItem = 0)
	{
		InitWrapper(() =>
		{
			mSelectCallback.AddListener(selectCallback);
			mDefaultSelectedItemId = defaultItem;
			mVisibleItemTypes.Clear();
			mVisibleItemTypes.AddRange(SupportItemTypes);
		});
	}

	private void MyGroup_onToggleChanged(TabItem toggle, bool isOn)
	{
		if (!isOn || (Object)(object)mSelectTab == (Object)(object)toggle)
		{
			return;
		}
		mSelectTab = toggle;
		List<ItemType> myTypes = ((Component)toggle).GetComponent<ItemTypesToggle>().myTypes;
		mVisibleItemTypes.Clear();
		foreach (ItemType item in myTypes)
		{
			if (!mIgnoreItemTypes.Contains(item))
			{
				mVisibleItemTypes.Add(item);
			}
		}
		ResetVisibleItem();
		UpdateDefaultSelected();
		RefreshContent();
	}

	public GameObject GuideToSelectItem(int itemId, UnityAction<int> callback)
	{
		mSelectCallback.AddListener(callback);
		if (TrySelectTargetItem(itemId, out mDefaultSelectedIndex))
		{
			return ScrollToItem(mDefaultSelectedIndex);
		}
		Debug.LogError("没有找到目标合成物品：" + itemId);
		return null;
	}
	private void Test()
	{
		ScrollToItem(5);
	}

	private GameObject ScrollToItem(int index)
	{
		mScroll.RefillCells(index);
		GameObject gameObject = ((Component)mSelectItem).gameObject;
		mSelectItem.ItemIcon.SetAttachment(ItemIconAttachmentType.GotTip, show: false);
		mDefaultSelectedIndex = 0;
		mSelectItem = null;
		return gameObject;
	}

	private void InstantiateItems()
	{
		if (mMergeItemDict == null)
		{
			mMergeItemDict = new Dictionary<ItemType, List<ItemInfo>>();
		}
		ItemMergeInfo[] all = Services.Recipes;

		IItemMergeViewServices mainPlayer = Services;
		foreach (KeyValuePair<ItemType, List<ItemInfo>> item in mMergeItemDict)
		{
			item.Value.Clear();
		}
		ItemMergeInfo[] array = all;
		foreach (ItemMergeInfo itemMergeInfo in array)
		{
			ItemInfo itemInfo = Services.GetItem(itemMergeInfo.ProductId);
			if (!mMergeItemDict.TryGetValue(Services.GetItemType(itemInfo), out var value))
			{
				value = new List<ItemInfo>();
				mMergeItemDict.Add(Services.GetItemType(itemInfo), value);
			}
			if (!mainPlayer.IsFunctionLimited(itemInfo.ClassId))
			{
				value.Add(itemInfo);
			}
		}
		SortItems();
	}

	private void HandlerIgnoreItemType()
	{
		mIgnoreItemTypes.Clear();
		Dictionary<ItemType, List<ItemInfo>>.KeyCollection keys = mMergeItemDict.Keys;
		IItemMergeViewServices mainPlayer = Services;
		foreach (ItemType item in keys)
		{
			List<ItemInfo> list = mMergeItemDict[item];
			bool flag = true;
			foreach (ItemInfo item2 in list)
			{
				if (!mainPlayer.IsFunctionLimited(item2.ClassId))
				{
					flag = false;
					break;
				}
			}
			if (flag)
			{
				mIgnoreItemTypes.Add(item);
			}
		}
	}

	private void SortItems()
	{
		foreach (KeyValuePair<ItemType, List<ItemInfo>> item in mMergeItemDict)
		{
			item.Value.Sort((ItemInfo a, ItemInfo b) =>
			{
				bool flag = Services.IsFunctionLimited(a.ClassId);
				bool flag2 = Services.IsFunctionLimited(b.ClassId);
				return (flag != flag2) ? (flag ? 1 : (-1)) : Services.CompareItems(a, b);
			});
		}
	}

	private void ResetVisibleItem()
	{
		mTotalCount = 0;
		mScroll.ClearCells();
		mTitleIndex = new HashSet<int>();
		foreach (ItemType mVisibleItemType in mVisibleItemTypes)
		{
			mTitleIndex.Add(mTotalCount);
			mTotalCount++;
			if (mMergeItemDict.TryGetValue(mVisibleItemType, out var value))
			{
				mTotalCount += Mathf.CeilToInt(1f * (float)value.Count / (float)mRowNum);
			}
		}
	}

	private void UpdateDefaultSelected()
	{
		mSelectItem = null;
		mDefaultSelectedIndex = 0;
		TrySelectTargetItem(mDefaultSelectedItemId, out mDefaultSelectedIndex);
	}

	private bool TrySelectTargetItem(int itemId, out int rowIndex)
	{
		int num = 0;
		foreach (ItemType mVisibleItemType in mVisibleItemTypes)
		{
			num++;
			if (!mMergeItemDict.TryGetValue(mVisibleItemType, out var value))
			{
				continue;
			}
			for (int i = 0; i < value.Count; i++)
			{
				if (value[i].ClassId == itemId)
				{
					rowIndex = num + i / mRowNum;
					return true;
				}
			}
			num += Mathf.CeilToInt(1f * (float)value.Count / (float)mRowNum);
		}
		rowIndex = 0;
		return false;
	}

	private void RefreshContent()
	{
		mEmptyTipSwitcher.SetState(mTotalCount == 0);
		mScroll.totalCount = mTotalCount;
		int num = mDefaultSelectedIndex - 2;
		num = ((num >= 0) ? num : 0);
		mScroll.RefillCells(num);
	}

	public void ProvideData(Transform transform, int index)
	{
		if (TryGetItemInfoByIndex(index, ref mCacheInfo, out var itemType))
		{
			ComposeTargetPanelContainer composeTargetPanelContainer = default;
			if (!((Component)transform).TryGetComponent<ComposeTargetPanelContainer>(out composeTargetPanelContainer))
			{
				return;
			}
			composeTargetPanelContainer.Init(mPool);
			{
				foreach (ItemInfo item in mCacheInfo)
				{
					ComposeTargetPanelListItem listItem = GenerateListItem(item, composeTargetPanelContainer.Slot);
					composeTargetPanelContainer.AddItem(listItem);
				}
				return;
			}
		}
		ItemListTypeMultiText itemListTypeMultiText = default;
		if (((Component)transform).TryGetComponent<ItemListTypeMultiText>(out itemListTypeMultiText))
		{
			string titleKey = GetTitleKey(itemType);
			itemListTypeMultiText.SetKey(titleKey);
		}
	}

	public int Scroll_OnGetPrefabIdxByIdx(int index)
	{
		if (mTitleIndex.Contains(index))
		{
			return 0;
		}
		return 1;
	}

	private bool TryGetItemInfoByIndex(int index, ref List<ItemInfo> resultInfo, out ItemType itemType)
	{
		int num = 0;
		resultInfo.Clear();
		foreach (ItemType mVisibleItemType in mVisibleItemTypes)
		{
			ItemType key = (itemType = mVisibleItemType);
			if (num == index)
			{
				return false;
			}
			num++;
			if (!mMergeItemDict.TryGetValue(key, out var value))
			{
				continue;
			}
			int num2 = Mathf.CeilToInt(1f * (float)value.Count / (float)mRowNum);
			if (index < num + num2)
			{
				int num3 = (index - num) * mRowNum;
				for (int i = 0; i < mRowNum; i++)
				{
					if (num3 >= value.Count)
					{
						break;
					}
					ItemInfo item = value[num3];
					resultInfo.Add(item);
					num3++;
				}
				return true;
			}
			num += num2;
		}
		Debug.LogError("合成目标获取错误。错误的编号：" + index);
		itemType = ItemType.None;
		return false;
	}

	private void SelectItem(ComposeTargetPanelListItem item)
	{
		if ((Object)(object)item != (Object)null && item.IsLimit())
		{
			PopLimit(item.ItemInfo);
		}
		else if (!((Object)(object)item == (Object)(object)mSelectItem))
		{
			if ((Object)(object)mSelectItem != (Object)null && (Object)(object)mSelectItem.ItemIcon != (Object)null)
			{
				mSelectItem.ItemIcon.SetAttachment(ItemIconAttachmentType.GotTip, show: false);
			}
			mSelectItem = item;
			if ((Object)(object)mSelectItem != (Object)null)
			{
				mSelectItem.ItemIcon.SetAttachment(ItemIconAttachmentType.GotTip, show: true);
				mSelectCallback?.Invoke(item.ItemInfo.ClassId);
			}
		}
	}

	private ComposeTargetPanelListItem GenerateListItem(ItemInfo itemInfo, Transform trans)
	{
		ComposeTargetPanelListItem composeTargetPanelListItem = mPool.Borrow(trans);
		composeTargetPanelListItem.Init(itemInfo);
		ComposeTargetPanelListItem composeTargetPanelListItem2 = composeTargetPanelListItem;
		if (composeTargetPanelListItem2.OnClickAction == null)
		{
			composeTargetPanelListItem2.OnClickAction = SelectItem;
		}
		if (itemInfo.ClassId == mDefaultSelectedItemId)
		{
			mSelectItem = composeTargetPanelListItem;
			composeTargetPanelListItem.ItemIcon.SetAttachment(ItemIconAttachmentType.GotTip, show: true);
		}
		return composeTargetPanelListItem;
	}

	private string GetTitleKey(ItemType itemType)
	{
		return $"ui_compose_target_panel_title_{itemType}";
	}

	private void PopLimit(ItemInfo itemInfo)
    {
        IItemMergeViewLimit functionLimitInfo = Services.GetLimit(itemInfo.ClassId);
        ItemMergeViewText desc;
        if (!functionLimitInfo.TryGetLimitDescribable(Services.Player, out desc)) desc = functionLimitInfo.GetLimitText();
        Services.Broadcast(desc.Key, desc.Args);
    }
}

}
