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

using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
public enum ComparerOrderType { Asc, Desc }
public class ItemMergeViewComparer
{
    private readonly Func<ItemInfo, ItemType> itemType;
    private readonly Func<ItemInfo, int> rank;
    private readonly int playerExpItemId;
    public ItemMergeViewComparer(Func<ItemInfo, ItemType> itemType, Func<ItemInfo, int> rank, int playerExpItemId)
    { this.itemType = itemType; this.rank = rank; this.playerExpItemId = playerExpItemId; }
	protected virtual List<(ItemComparerType comparerType, ComparerOrderType orderType)> DefaultComparerPriorityList { get; set; } = new List<(ItemComparerType, ComparerOrderType)>
	{
		(ItemComparerType.Type, ComparerOrderType.Desc),
		(ItemComparerType.Quality, ComparerOrderType.Desc),
		(ItemComparerType.ClassId, ComparerOrderType.Desc)
	};

	protected virtual List<(ItemComparerType comparerType, ComparerOrderType orderType)> CookingFormulaComparerPriorityList { get; set; } = new List<(ItemComparerType, ComparerOrderType)>
	{
		(ItemComparerType.Quality, ComparerOrderType.Asc),
		(ItemComparerType.ClassId, ComparerOrderType.Asc)
	};

	protected virtual List<(ItemComparerType comparerType, ComparerOrderType orderType)> RewardItemComparerPriorityList { get; set; } = new List<(ItemComparerType, ComparerOrderType)>
	{
		(ItemComparerType.Designated, ComparerOrderType.Desc),
		(ItemComparerType.Quality, ComparerOrderType.Desc),
		(ItemComparerType.ClassId, ComparerOrderType.Asc)
	};

public static int ComparerResult(long x, long y, ComparerOrderType type)
	{
		switch (type)
		{
		case ComparerOrderType.Asc:
			return ConvertLong2IntForSort(x - y);
		case ComparerOrderType.Desc:
			return ConvertLong2IntForSort(y - x);
		default:
		{
			Debug.LogError("unsupport comparerOrderType : " + type);
			return 0;
		}
		}
	}

public virtual int DefaultComparer(ItemInfo x, ItemInfo y)
	{
		return Comparer(x, y, DefaultComparerPriorityList);
	}

public int CookingFormulaComparer(ItemInfo x, ItemInfo y)
	{
		return Comparer(x, y, CookingFormulaComparerPriorityList);
	}

public virtual int RewardItemComparer(ItemInfo x, ItemInfo y)
	{
		return Comparer(x, y, RewardItemComparerPriorityList);
	}

protected virtual long GetScore(ItemInfo itemInfo, ItemComparerType comparerType)
	{
		return comparerType switch
		{
			ItemComparerType.Designated => (playerExpItemId == itemInfo.ClassId) ? 1 : 0,
			ItemComparerType.Type => (long)itemType(itemInfo),
			ItemComparerType.ClassId => itemInfo.ClassId,
			ItemComparerType.Quality => (long)itemInfo.Quality,
			ItemComparerType.Rank => rank(itemInfo),
			_ => 0L,
		};
	}

protected int Comparer(ItemInfo x, ItemInfo y, List<(ItemComparerType comparerType, ComparerOrderType orderType)> priorityList)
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
}
