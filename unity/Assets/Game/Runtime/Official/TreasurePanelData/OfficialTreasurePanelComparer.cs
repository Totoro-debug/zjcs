// Original element-page ordering; shared comparison loop and explicit live player callbacks.
using System;
using System.Collections.Generic;
namespace Zjcs.Official.TreasurePanelData
{
public sealed class OfficialTreasurePanelComparer
{
    private readonly ITreasureElementComparerSource Source;
    public Func<PanelItem,bool,bool> OnCheckUpgradeTreasure;
    public Func<PanelItem,bool,bool> OnCheckWakeUpTreasure;
    public OfficialTreasurePanelComparer(ITreasureElementComparerSource source)
    {Source=source??throw new ArgumentNullException(nameof(source));}
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> TreasurePanelComparerPropPriorityList=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Prop,ComparerOrderType.Asc),(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> AscTreasurePanelComparerPropPriorityList=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Prop,ComparerOrderType.Desc),(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> TreasurePanelComparerLevelPriorityList=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> AscTreasurePanelComparerLevelPriorityList=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> TreasurePanelComparerQualityPriorityList=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Quality,ComparerOrderType.Desc),(ItemComparerType.CanActive,ComparerOrderType.Asc),(ItemComparerType.CanMerge,ComparerOrderType.Asc),(ItemComparerType.CanUpgrade,ComparerOrderType.Desc),(ItemComparerType.CanWakeUp,ComparerOrderType.Desc),(ItemComparerType.Active,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> AscTreasurePanelComparerQualityPriorityList=new List<(ItemComparerType,ComparerOrderType)>{(ItemComparerType.Quality,ComparerOrderType.Asc),(ItemComparerType.CanActive,ComparerOrderType.Asc),(ItemComparerType.CanMerge,ComparerOrderType.Asc),(ItemComparerType.CanUpgrade,ComparerOrderType.Desc),(ItemComparerType.CanWakeUp,ComparerOrderType.Desc),(ItemComparerType.Active,ComparerOrderType.Desc),(ItemComparerType.Star,ComparerOrderType.Desc),(ItemComparerType.ClassId,ComparerOrderType.Desc)};
public int TreasurePanelComparerPropPriority(PanelItem x, PanelItem y)
	{
		return OfficialTreasurePanelData.Compare(x, y, GetScore, TreasurePanelComparerPropPriorityList);
	}
public int AscTreasurePanelComparerPropPriority(PanelItem x, PanelItem y)
	{
		return OfficialTreasurePanelData.Compare(x, y, GetScore, AscTreasurePanelComparerPropPriorityList);
	}
public int TreasurePanelComparerPropPriorityByIsReverse(PanelItem x, PanelItem y, bool isReverse)
	{
		if (isReverse)
		{
			return AscTreasurePanelComparerPropPriority(x, y);
		}
		return TreasurePanelComparerPropPriority(x, y);
	}
public int TreasurePanelComparerLevelPriority(PanelItem x, PanelItem y)
	{
		return OfficialTreasurePanelData.Compare(x, y, GetScore, TreasurePanelComparerLevelPriorityList);
	}
public int AscTreasurePanelComparerLevelPriority(PanelItem x, PanelItem y)
	{
		return OfficialTreasurePanelData.Compare(x, y, GetScore, AscTreasurePanelComparerLevelPriorityList);
	}
public int TreasurePanelComparerLevelPriorityByIsReverse(PanelItem x, PanelItem y, bool isReverse)
	{
		if (isReverse)
		{
			return AscTreasurePanelComparerLevelPriority(x, y);
		}
		return TreasurePanelComparerLevelPriority(x, y);
	}
public int TreasurePanelComparerQualityPriority(PanelItem x, PanelItem y)
	{
		return OfficialTreasurePanelData.Compare(x, y, GetScore, TreasurePanelComparerQualityPriorityList);
	}
public int AscTreasurePanelComparerQualityPriority(PanelItem x, PanelItem y)
	{
		return OfficialTreasurePanelData.Compare(x, y, GetScore, AscTreasurePanelComparerQualityPriorityList);
	}
public int TreasurePanelComparerQualityPriorityByIsReverse(PanelItem x, PanelItem y, bool isReverse)
	{
		if (isReverse)
		{
			return AscTreasurePanelComparerQualityPriority(x, y);
		}
		return TreasurePanelComparerQualityPriority(x, y);
	}
private long GetScore(PanelItem itemData,ItemComparerType comparerType)
    {
        if(itemData==null)return 0L;
        var param=itemData.State;
        return comparerType switch { ItemComparerType.Active => (param != null && param.Active) ? 1 : 0,
ItemComparerType.CanActive => (param != null && param.Active) ? 1 : 0,
ItemComparerType.CanMerge => (itemData.Info.ItemType == ItemType.TreasurePiece) ? 1 : 0,
ItemComparerType.CanUpgrade => (itemData.State != null && CanUpgradeTreasure(itemData, autoMerge: true)) ? 1 : 0,
ItemComparerType.CanWakeUp => (itemData.State != null && CanWakeUpTreasure(itemData, autoMerge: true)) ? 1 : 0,
ItemComparerType.ClassId => itemData.Id,
ItemComparerType.Prop => GetPropScore(itemData?.Info),
ItemComparerType.Quality => (long)itemData.Info.Quality,
ItemComparerType.Star => param?.Star ?? 0, _ => throw new InvalidOperationException("Unexpected original element comparison key.") };
    }
private long GetPropScore(PanelItemInfo itemInfo)
	{
		if (itemInfo == null)
		{
			return 0L;
		}
		int key;
		if (itemInfo.ItemType == ItemType.TreasurePiece)
		{
			key = Source.GetTreasureIdByPieceId(itemInfo.ClassId);
		}
		else
		{
			if (itemInfo.ItemType != ItemType.Treasure)
			{
				UnityEngine.Debug.LogError("Item:"+itemInfo.ClassId+" is not treasure or treasurePiece!");
				return 0L;
			}
			key = itemInfo.ClassId;
		}
		return (long)Source.GetFirstLevelProp(key);
	}
private bool CanUpgradeTreasure(PanelItem itemData, bool autoMerge)
	{
		return OnCheckUpgradeTreasure?.Invoke(itemData, autoMerge) ?? false;
	}
private bool CanWakeUpTreasure(PanelItem itemData, bool autoMerge)
	{
		return OnCheckWakeUpTreasure?.Invoke(itemData, autoMerge) ?? false;
	}
}
}
