// Original layered item-list controller; shared controls and explicit owner services.
namespace Zjcs.Official.ItemFilterListUI
{
using System;
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.PartnersUI;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemInfo=Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap=Zjcs.Official.ProfessionUI.IProfessionItemData;
using LanguageUtils=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage;
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class MultiLayerItemPanel : MonoBehaviour, LoopScrollMultiDataSource
{
    [NonSerialized] public Func<GameObject,Transform,bool,GameObject> InstantiateItem;

	[Header("筛选排序")]
	public FilterSortPanel FilterSortPanel;

	public GameObject SearchFailedPanel;

	[SerializeField]
	private MultiLanguageText mSearchFailedText;

	[SerializeField]
	private string mNoDataTextKey;

	[SerializeField]
	private string mNoDataAfterFilterTextKey;

	[Header("显示内容")]
	public GameObject ContentPanel;

	public BaseMultiLayerItemSet DefaultItemSet;

	public LoopVerticalScrollRectMulti LoopScroll;

	private MultiLayerPrefabSource mPrefabSource;

	protected ShowMultiLayerItemInfoResultInfo mResultInfo;

	protected Dictionary<int, MultiLayerItemInfo> mRefreshInfo;

	public Action OnFillItemCompleted;

	public SafeAction<GameObject, ShowMultiLayerItemInfo> OnItemRefresh = new SafeAction<GameObject, ShowMultiLayerItemInfo>();

	public IShowMultiLayerSourceOperation SourceOperation { get; set; }

	public List<ShowMultiLayerItemInfo> DataSourceList { get; protected set; } = new List<ShowMultiLayerItemInfo>();

	protected void OnEnable()
	{
		FilterSortPanel.OnFilterOptionChanged += RefreshContent;
		LoopScroll.OnGetPrefabIdxByItemIdx += LoopScroll_OnGetPrefabIdxByItemIdx;
	}

	protected void OnDisable()
	{
		LoopScroll.OnGetPrefabIdxByItemIdx -= LoopScroll_OnGetPrefabIdxByItemIdx;
		FilterSortPanel.OnFilterOptionChanged -= RefreshContent;
		LoopScroll.ClearCells();
	}

	public virtual void Show(IShowMultiLayerSourceOperation sourceOperation)
	{
		SeuptLoopScrollSources();
		SetSourceOperation(sourceOperation);
		GetDataSources();
		OnResetFilterSort();
		FilterSortPanel.Reset();
		RefreshContent();
	}

	private void SeuptLoopScrollSources()
	{
		if (mPrefabSource == null)
		{
			mPrefabSource = new MultiLayerPrefabSource();
			LoopScroll.PrefabSource = mPrefabSource;
			LoopScroll.dataSource = this;
		}
	}

	public MultiLayerItemInfo GetItemLayerInfoByIndex(int index)
	{
		mRefreshInfo.TryGetValue(index, out var value);
		return value;
	}

	private void SetSourceOperation(IShowMultiLayerSourceOperation sourceOperation)
    {
        SourceOperation=sourceOperation;
        if(SourceOperation==null) Debug.LogError("多层结构的物品列表显示组件的数据源接口对象<MultiLayerItemPanel.SourceOperation>为空！！！");
    }

	protected int LoopScroll_OnGetPrefabIdxByItemIdx(int itemIdx)
	{
		return (int)mRefreshInfo[itemIdx].ItemPrefabType;
	}

	public void Refresh()
	{
		GetDataSources();
		RefreshContent();
	}

	private void GetDataSources()
	{
		List<ShowMultiLayerItemInfo> sources = SourceOperation.GetSources();
		DataSourceList.Clear();
		DataSourceList.AddRange(sources);
	}

	protected void OnResetFilterSort()
	{
		SourceOperation.OnResetFilterSort();
	}

	public void RefreshContent(Dictionary<CommonFilterType, HashSet<object>> filterInfos = null)
	{
		if (filterInfos == null)
		{
			filterInfos = FilterSortPanel.FilterResult;
		}
		LoopScroll.ClearCells();
		int count = DataSourceList.Count;
		List<ShowMultiLayerItemInfo> sources = SourceOperation.SelectResult(DataSourceList, filterInfos);
		List<ShowMultiLayerItemInfo> sources2 = SourceOperation.SortResult(sources);
		mResultInfo = SourceOperation.OnRefreshContent(sources2);
		(Dictionary<int, MultiLayerItemInfo>, int) tuple = mResultInfo.Mode switch
		{
			ShowMultiLayerContentMode.NoneLayer => RefreshContentAsNoneLayer(mResultInfo.ResultsForNoneLayer), 
			ShowMultiLayerContentMode.OneLayer => RefreshContentAsOneLayer(mResultInfo.ResultsForOneLayer), 
			_ => RefreshContentAsTowLayer(mResultInfo.ResultsForTowLayer), 
		};
		(mRefreshInfo, _) = tuple;
		mPrefabSource.RefreshInfo = mRefreshInfo;
		LoopScroll.totalCount = tuple.Item2;
		LoopScroll.RefillCells(0, 0f, OnFillItemCompleted);
		if ((Object)(object)SearchFailedPanel != (Object)null)
		{
			SearchFailedPanel.SetActive(count == 0 || tuple.Item2 == 0);
		}
		if ((Object)(object)mSearchFailedText != (Object)null)
		{
			string key = ((count == 0) ? mNoDataTextKey : mNoDataAfterFilterTextKey);
			mSearchFailedText.SetKey(key);
		}
	}

	public void ProvideData(Transform transform, int index)
	{
		if (mRefreshInfo.TryGetValue(index, out var value))
		{
			value.ProvideFunc(transform, index);
		}
	}

	protected int RefreshContentForTypeText(int index, Dictionary<int, MultiLayerItemInfo> funcDict, LanguageUtils.TextKeyArgWrap typeText)
	{
		MultiLayerItemInfo multiLayerItemInfo = new MultiLayerItemInfo();
		funcDict[index++] = multiLayerItemInfo;
		multiLayerItemInfo.ItemPrefabType = MultiLayerItemPrefabType.Text;
		multiLayerItemInfo.ProvideFunc = (Transform trans, int num) =>
		{
			((Component)trans).GetComponent<ItemListTypeMultiText>().FormatKey(typeText.Key, typeText.Args);
		};
		return index;
	}

	protected virtual int RefreshContentForItemSet(int index, Dictionary<int, MultiLayerItemInfo> funcDict, List<ShowMultiLayerItemInfo> list, LanguageUtils.TextKeyArgWrap subTypeText)
	{
		int maxCntInSet = DefaultItemSet.ItemSlot.childCount;
		int rowCount = (int)Math.Ceiling((decimal)list.Count / (decimal)maxCntInSet);
		for (int i = 0; i < rowCount; i++)
		{
			int indexInSet = i;
			SetMultiLayerItemInfo setMultiLayerItemInfo = new SetMultiLayerItemInfo();
			setMultiLayerItemInfo.ItemPrefabType = MultiLayerItemPrefabType.Set;
			for (int j = 0; j < maxCntInSet; j++)
			{
				int num = indexInSet * maxCntInSet + j;
				if (num < list.Count)
				{
					setMultiLayerItemInfo.ItemIds.Add(list[num].ItemInfo.ClassId);
				}
			}
			funcDict[index++] = setMultiLayerItemInfo;
			setMultiLayerItemInfo.ReturnFunc = (Transform trans, int num2) =>
			{
				BaseMultiLayerItemSet component = ((Component)trans).GetComponent<BaseMultiLayerItemSet>();
				ClearItemSlot(component);
			};
			setMultiLayerItemInfo.ProvideFunc = (Transform trans, int setIndex) =>
			{
				BaseMultiLayerItemSet component = ((Component)trans).gameObject.GetComponent<BaseMultiLayerItemSet>();
				RefreshItemSet(component, rowCount, setIndex);
				if (indexInSet == 0 && subTypeText.IsValid)
				{
					component.TypeTitle.SetKey(subTypeText.Key, subTypeText.Args);
					component.TypeTitleGo.SetActive(true);
				}
				else
				{
					component.TypeTitleGo.SetActive(false);
				}
				for (int k = 0; k < maxCntInSet; k++)
				{
					int num2 = indexInSet * maxCntInSet + k;
					Transform child = component.ItemSlot.GetChild(k);
					if (num2 < list.Count)
					{
						component.OnRefreshItem(child, list[num2]);
						((Component)child).gameObject.SetActive(true);
						OnItemRefresh.Invoke(((Component)child).gameObject, list[num2]);
					}
					else
					{
						((Component)child).gameObject.SetActive(false);
					}
				}
				LayoutRebuilder.ForceRebuildLayoutImmediate(component.RectTransform);
			};
		}
		return index;
	}

	protected (Dictionary<int, MultiLayerItemInfo>, int) RefreshContentAsNoneLayer(List<ShowMultiLayerItemInfo> sources)
	{
		Dictionary<int, MultiLayerItemInfo> dictionary = new Dictionary<int, MultiLayerItemInfo>();
		int index = 0;
		index = RefreshContentForItemSet(index, dictionary, sources, LanguageUtils.TextKeyArgWrap.sEmpty);
		return (dictionary, index);
	}

	protected (Dictionary<int, MultiLayerItemInfo>, int) RefreshContentAsOneLayer(List<ShowMultiLayerItemInfoForOneLayer> sources)
	{
		Dictionary<int, MultiLayerItemInfo> dictionary = new Dictionary<int, MultiLayerItemInfo>();
		int num = 0;
		for (int i = 0; i < sources.Count; i++)
		{
			ShowMultiLayerItemInfoForOneLayer showMultiLayerItemInfoForOneLayer = sources[i];
			num = RefreshContentForTypeText(num, dictionary, showMultiLayerItemInfoForOneLayer.TypeText);
			num = RefreshContentForItemSet(num, dictionary, showMultiLayerItemInfoForOneLayer.InfoList, LanguageUtils.TextKeyArgWrap.sEmpty);
		}
		return (dictionary, num);
	}

	protected (Dictionary<int, MultiLayerItemInfo>, int) RefreshContentAsTowLayer(List<ShowMultiLayerItemInfoForTwoLayer> sources)
	{
		Dictionary<int, MultiLayerItemInfo> dictionary = new Dictionary<int, MultiLayerItemInfo>();
		int num = 0;
		for (int i = 0; i < sources.Count; i++)
		{
			ShowMultiLayerItemInfoForTwoLayer showMultiLayerItemInfoForTwoLayer = sources[i];
			num = RefreshContentForTypeText(num, dictionary, showMultiLayerItemInfoForTwoLayer.MainTypeText);
			for (int j = 0; j < showMultiLayerItemInfoForTwoLayer.SubLayerInfos.Count; j++)
			{
				ShowMultiLayerItemInfoForOneLayer showMultiLayerItemInfoForOneLayer = showMultiLayerItemInfoForTwoLayer.SubLayerInfos[j];
				num = RefreshContentForItemSet(num, dictionary, showMultiLayerItemInfoForOneLayer.InfoList, showMultiLayerItemInfoForOneLayer.TypeText);
			}
		}
		return (dictionary, num);
	}

	protected virtual void ClearItemSlot(BaseMultiLayerItemSet itemSet)
	{
		itemSet.OnClearItemSlot();
	}

	protected virtual void RefreshItemSet(BaseMultiLayerItemSet itemSet, int setCount, int setIndex)
	{
		itemSet.OnRefreshItemSet(setCount, setIndex);
	}
}

}
