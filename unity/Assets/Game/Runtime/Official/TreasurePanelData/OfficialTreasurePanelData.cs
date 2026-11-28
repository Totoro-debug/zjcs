// Original player list methods and selected default comparisons; source receipt records API substitutions.
using System;
using System.Collections.Generic;
using System.Linq;
using TreasureRowData=Zjcs.Official.TreasurePanelUI.TreasureRowData;
namespace Zjcs.Official.TreasurePanelData
{
public sealed class OfficialTreasurePanelData
{
    private readonly ITreasurePanelDataSource Source;
    private List<int> mTreasures;
    private readonly List<int> mNonSuitTreasures=new List<int>();
    private List<PanelItemInfo> mOrderedSuit;
    public bool TreasureSummaryIsDirty {get;private set;}=true;
    public bool TreasurePieceTabIsDirty {get;private set;}=true;
    public readonly List<TreasureRowData> TreasureSummaryDatum=new List<TreasureRowData>();
    public readonly List<int> TreasurePiecesDatum=new List<int>();
    public readonly Dictionary<ElementType,Dictionary<Quality,List<int>>> TreasureElementCatalog=new Dictionary<ElementType,Dictionary<Quality,List<int>>>();
    public readonly Dictionary<ElementType,int> TreasureElementCount=new Dictionary<ElementType,int>();
    private static readonly IEnumerable<ElementType> sElementTypes=PanelEnumValues.GetEnumValuesExceptSomeValues<ElementType>(ElementType.None,ElementType.Abyss);
    private static readonly IEnumerable<Quality> sQualityWithOrder=PanelEnumValues.GetEnumReverseValuesExceptSomeValues<Quality>(default(Quality));
    public event Action<PanelItem> OnTreasureAdd;
    public event Action<PanelItem,bool> OnTreasurePiecesRefresh;
    public OfficialTreasurePanelData(ITreasurePanelDataSource source)
    {Source=source??throw new ArgumentNullException(nameof(source));InitTreasureSummary();InitTreasureElement();}
    private bool HasItem(int id,long count)=>Source.GetItemAmount(id)>=count;
    public int CompareTreasure(int x,int y)=>Compare(Source.GetItemById(x),Source.GetItemById(y),TreasureScore,treasurePriority);
    public int ComparePiece(int x,int y)=>Compare(Source.GetItemInfo(x),Source.GetItemInfo(y),PieceScore,piecePriority);
    private int CompareSuit(PanelItemInfo x,PanelItemInfo y)=>Compare(x,y,InfoScore,suitPriority);
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> treasurePriority=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Owned,ComparerOrderType.Desc),(ItemComparerType.Active,ComparerOrderType.Desc),(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> piecePriority=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Owned,ComparerOrderType.Desc),(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.Progress,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> suitPriority=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Quality,ComparerOrderType.Desc)};
private void InitTreasureSummary()
	{
		mTreasures = (from it in Source.GetItemsByType(ItemType.Treasure)
			select it.ClassId).ToList();
		foreach (int mTreasure in mTreasures)
		{
			if (Source.GetSuitClassIdByTreasure(mTreasure) == 0)
			{
				mNonSuitTreasures.Add(mTreasure);
			}
		}
		mOrderedSuit = (from it in Source.GetSuits()
			select it.ItemInfo).ToList();
		mOrderedSuit.Sort(CompareSuit);
	}
public void RefreshTreasures()
	{
		if (TreasureSummaryIsDirty)
		{
			TreasureSummaryIsDirty = false;
			DoRefreshTreasureSummary();
		}
		if (TreasurePieceTabIsDirty)
		{
			TreasurePieceTabIsDirty = false;
			RefreshTreasurePieces();
		}
	}
private void DoRefreshTreasureSummary()
	{
		TreasureSummaryDatum.Clear();
		RefreshTreasureSummarySuit();
	}
private void RefreshTreasureSummarySuit()
	{
		int num = 0;
		bool flag = false;
		foreach (PanelItemInfo item in mOrderedSuit)
		{
			PanelSuitInfo treasureSuitInfo = item.PartInfo as PanelSuitInfo;
			treasureSuitInfo.Treasures.Sort(CompareTreasure);
			flag = false;
			foreach (int treasure in treasureSuitInfo.Treasures)
			{
				if (HasItem(treasure, 1L))
				{
					flag = true;
					break;
				}
			}
			if (!flag)
			{
				continue;
			}
			TreasureRowData treasureRowData = new TreasureRowData
			{
				TitleKey = Source.GetItemNameKey(treasureSuitInfo.ClassId)
			};
			num = 0;
			foreach (int treasure2 in treasureSuitInfo.Treasures)
			{
				if (num != 0 && num % TreasureRowData.kCountPerRow == 0)
				{
					TreasureSummaryDatum.Add(treasureRowData);
					treasureRowData = new TreasureRowData();
				}
				treasureRowData.Treasures.Add(treasure2);
				num++;
			}
			if (treasureRowData.Treasures.Count > 0)
			{
				TreasureSummaryDatum.Add(treasureRowData);
			}
		}
	}
private void RefreshTreasureSummaryNonSuit()
	{
		int num = 0;
		TreasureRowData treasureRowData = new TreasureRowData
		{
			TitleKey = "treasure_nosuit_title"
		};
		mNonSuitTreasures.Sort(CompareTreasure);
		foreach (int mNonSuitTreasure in mNonSuitTreasures)
		{
			if (HasItem(mNonSuitTreasure, 1L))
			{
				if (num != 0 && num % TreasureRowData.kCountPerRow == 0)
				{
					TreasureSummaryDatum.Add(treasureRowData);
					treasureRowData = new TreasureRowData();
				}
				treasureRowData.Treasures.Add(mNonSuitTreasure);
				num++;
			}
		}
		if (treasureRowData.Treasures.Count > 0)
		{
			TreasureSummaryDatum.Add(treasureRowData);
		}
	}
private void RefreshTreasurePieces()
	{
		TreasurePiecesDatum.Clear();
		TreasurePiecesDatum.AddRange(from it in Source.FindItemsByType(ItemType.TreasurePiece)
			select it.Id);
		TreasurePiecesDatum.Sort(ComparePiece);
	}
private void AppendTreasure(PanelItem itemData)
	{
		ElementType elementType = itemData.Info.ElementType;
		Quality quality = itemData.Info.Quality;
		TreasureElementCatalog[elementType][quality].Add(itemData.Id);
		TreasureElementCount[itemData.Info.ElementType]++;
	}
public void TreasureRefresh(PanelItem itemData, bool isNew)
	{
		TreasureSummaryIsDirty = true;
		ElementType elementType = itemData.Info.ElementType;
		Quality quality = itemData.Info.Quality;
		if (TreasureElementCatalog.TryGetValue(elementType, out var value) && value.TryGetValue(quality, out var value2) && value2.Contains(itemData.Id))
		{
			TreasureElementCatalog[itemData.Info.ElementType][itemData.Info.Quality].Sort(CompareTreasure);
			return;
		}
		AppendTreasure(itemData);
		TreasureElementCatalog[itemData.Info.ElementType][itemData.Info.Quality].Sort(CompareTreasure);
		OnTreasureAdd?.Invoke(itemData);
	}
public void ItemCountUpdate(PanelItem itemData, long preCount)
{
if (itemData.Info.ItemType == ItemType.TreasurePiece)
		{
			TreasurePieceTabIsDirty = true;
			OnTreasurePiecesRefresh?.Invoke(itemData, preCount == 0);
		}
}
private void InitTreasureElement()
	{
		foreach (ElementType sElementType in sElementTypes)
		{
			if (!TreasureElementCatalog.ContainsKey(sElementType))
			{
				TreasureElementCatalog.Add(sElementType, new Dictionary<Quality, List<int>>());
			}
			TreasureElementCount.TryAdd(sElementType, 0);
			foreach (Quality item in sQualityWithOrder)
			{
				if (!TreasureElementCatalog[sElementType].ContainsKey(item))
				{
					TreasureElementCatalog[sElementType].Add(item, new List<int>());
				}
			}
		}
		foreach (PanelItem item2 in Source.FindItemsByType(ItemType.Treasure))
		{
			AppendTreasure(item2);
		}
		foreach (KeyValuePair<ElementType, Dictionary<Quality, List<int>>> item3 in TreasureElementCatalog)
		{
			foreach (KeyValuePair<Quality, List<int>> item4 in item3.Value)
			{
				item4.Value.Sort(CompareTreasure);
			}
		}
	}
private long TreasureScore(PanelItem itemData,ItemComparerType comparerType)
    {
        if(itemData==null)return 0L;
        var param=itemData.State;
        return comparerType switch { ItemComparerType.Owned => (itemData != null) ? 1 : 0,
ItemComparerType.Active => (param != null && param.Active) ? 1 : 0,
ItemComparerType.Quality => (long)itemData.Info.Quality,
ItemComparerType.Star => param?.Star ?? 0,
ItemComparerType.ClassId => itemData.Id, _ => throw new InvalidOperationException("Unexpected original default treasure key.") };
    }
private long PieceScore(PanelItemInfo itemInfo, ItemComparerType comparerType)
	{
		switch (comparerType)
		{
		case ItemComparerType.Owned:
			return (Source.GetItemById(itemInfo.ClassId) != null) ? 1 : 0;
		case ItemComparerType.Count:
			return (int)Source.GetItemAmount(itemInfo.ClassId);
		case ItemComparerType.Progress:
		{
			long ownedTreasurePieceAmount = Source.GetItemAmount(itemInfo.ClassId);
			long needPieceAmountFromTreasurePiece = Source.GetTotalPieceRequirement(itemInfo.ClassId);
			return (int)(10000f * (float)ownedTreasurePieceAmount / (float)needPieceAmountFromTreasurePiece);
		}
		default:
			return InfoScore(itemInfo, comparerType);
		}
	}
    private static long InfoScore(PanelItemInfo itemInfo,ItemComparerType comparerType)
        =>comparerType==ItemComparerType.Quality?(long)itemInfo.Quality:throw new InvalidOperationException("Unexpected original default info key.");
internal static int Compare<T>(T x,T y,Func<T,ItemComparerType,long> GetScore, List<(ItemComparerType comparerType, ComparerOrderType orderType)> priorityList)
	{
		foreach (var priority in priorityList)
		{
			long score = GetScore(x, priority.comparerType);
			long score2 = GetScore(y, priority.comparerType);
			int num = ComparerResult(score, score2, priority.orderType);
			if (num != 0)
			{
				return num;
			}
		}
		return 0;
	}
public static int ComparerResult(long x, long y, ComparerOrderType type)
	{
		switch (type)
		{
		case ComparerOrderType.Asc:
			return ConvertLong2IntForSort(x - y);
		case ComparerOrderType.Desc:
			return ConvertLong2IntForSort(y - x);
		default: UnityEngine.Debug.LogError("unsupport comparerOrderType : " + type); return 0;
		}
	}
public static int ConvertLong2IntForSort(long longValue)
	{
		if (longValue == 0L)
		{
			return 0;
		}
		if (longValue <= 0)
		{
			return -1;
		}
		return 1;
	}
}
internal static class PanelEnumValues
{
public static T[] GetEnumValues<T>() where T : Enum
	{
		return (T[])Enum.GetValues(typeof(T));
	}
public static IEnumerable<T> GetEnumValuesExceptSomeValues<T>(params T[] exceptValues) where T : Enum
	{
		return GetEnumValues<T>().Except(exceptValues);
	}
public static IEnumerable<T> GetEnumReverseValuesExceptSomeValues<T>(params T[] exceptValues) where T : Enum
	{
		return GetEnumValuesExceptSomeValues(exceptValues).Reverse();
	}
}
}
