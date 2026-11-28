// Original TreasureElementTab list operations, composed by the enclosing native page.
using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureProperties;
using LanguageUtils=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage;
namespace Zjcs.Official.TreasurePanelUI
{
public sealed class TreasureElementList:IShowMultiLayerSourceOperation
{
    private readonly ITreasureElementListServices Services;
    public int CurrentElement;
    public TreasureSortType SortType,DefaultSortType;
    public bool IsReverse;
    public TreasureElementList(ITreasureElementListServices services)
    {Services=services??throw new ArgumentNullException(nameof(services));}
public List<ShowMultiLayerItemInfo> GetSources()
	{
		
		IEnumerable<IProfessionItemData> enumerable = from it in Services.FindItemsByType(305)
			where Services.GetElement(it.Info.ClassId) == CurrentElement
			select it;
		IEnumerable<IProfessionItemData> enumerable2 = from it in Services.FindItemsByType(306)
			where Services.GetElement(it.Info.ClassId) == CurrentElement && Services.PieceCanMerge(it.Info.ClassId)
			select it;
		List<ShowMultiLayerItemInfo> list = new List<ShowMultiLayerItemInfo>();
		
		foreach (IProfessionItemData item3 in enumerable)
		{
			if (!Services.IsTreasureInSlot(item3.Info.ClassId))
			{
				ShowMultiLayerItemInfo item = new ShowMultiLayerItemInfo
				{
					Data = Services.GetTreasure(item3.Id),
					ItemInfo = item3.Info,
					ItemData = item3
				};
				list.Add(item);
			}
		}
		foreach (IProfessionItemData item4 in enumerable2)
		{
			ShowMultiLayerItemInfo item2 = new ShowMultiLayerItemInfo
			{
				Data = Services.GetTreasure(Services.GetTreasureIdByPieceId(item4.Id)),
				ItemInfo = item4.Info,
				ItemData = item4
			};
			list.Add(item2);
		}
		return list;
	}
public List<ShowMultiLayerItemInfo> SortResult(List<ShowMultiLayerItemInfo> sources)
	{
		
		switch (SortType)
		{
		case TreasureSortType.Quality:
			sources.Sort((ShowMultiLayerItemInfo a, ShowMultiLayerItemInfo b) => Services.CompareQuality(a.ItemData, b.ItemData, IsReverse));
			break;
		case TreasureSortType.Prop:
			sources.Sort((ShowMultiLayerItemInfo a, ShowMultiLayerItemInfo b) => Services.CompareProp(a.ItemData, b.ItemData, IsReverse));
			break;
		default:
		{
			UnityEngine.Debug.LogWarning("未处理的排序类型："+SortType);
			break;
		}
		}
		return sources;
	}
public List<ShowMultiLayerItemInfo> SelectResult(List<ShowMultiLayerItemInfo> sources, Dictionary<CommonFilterType, HashSet<object>> filterInfos)
	{
		if (filterInfos.Count <= 0)
		{
			return sources;
		}
		sources = sources.Where((ShowMultiLayerItemInfo info) =>
		{
			foreach (KeyValuePair<CommonFilterType, HashSet<object>> filterInfo in filterInfos)
			{
				switch (filterInfo.Key)
				{
				case CommonFilterType.Quality:
					if (!filterInfo.Value.Contains((Zjcs.Official.PartnersUI.Quality)(int)info.ItemInfo.Quality))
					{
						return false;
					}
					break;
				case CommonFilterType.PropType:
					if (!filterInfo.Value.Contains(PropTypeToPropFilterType((ProfessionPropertyType)((TreasureInfo)info.Data).LevelPropTypes[0])))
					{
						return false;
					}
					break;
				}
			}
			return true;
		}).ToList();
		return sources;
	}
public ShowMultiLayerItemInfoResultInfo OnRefreshContent(List<ShowMultiLayerItemInfo> sources)
	{
		List<ShowMultiLayerItemInfoForOneLayer> list = new List<ShowMultiLayerItemInfoForOneLayer>();
		switch (SortType)
		{
		case TreasureSortType.Quality:
			SetupDataSources(sources, (ShowMultiLayerItemInfo info) => new LanguageUtils.TextKeyArgWrap(GetEnumKeyForTreasureCollect(info.ItemInfo.Quality)), list);
			break;
		case TreasureSortType.Prop:
			SetupDataSources(sources, PropKeySelector, list);
			break;
		default:
		{
			UnityEngine.Debug.LogWarning("未处理的排序类型："+SortType);
			break;
		}
		}
		return ShowMultiLayerItemInfoResultInfo.CreateOneLayerMode(list);
	}
private LanguageUtils.TextKeyArgWrap PropKeySelector(ShowMultiLayerItemInfo showMultiLayerItemInfo)
	{
		IProfessionItemInfo itemInfo = showMultiLayerItemInfo.ItemInfo;
		int key = ((Services.GetItemType(itemInfo.ClassId) != 306) ? itemInfo.ClassId : Services.GetTreasureIdByPieceId(itemInfo.ClassId));
		return new LanguageUtils.TextKeyArgWrap(GetEnumKeyForTreasureCollect((ProfessionPropertyType)Services.GetTreasure(key).LevelPropTypes[0]));
	}
private void SetupDataSources(List<ShowMultiLayerItemInfo> sources, Func<ShowMultiLayerItemInfo, LanguageUtils.TextKeyArgWrap> keySelector, List<ShowMultiLayerItemInfoForOneLayer> resultList)
	{
		foreach (IGrouping<LanguageUtils.TextKeyArgWrap, ShowMultiLayerItemInfo> item2 in sources.GroupBy(keySelector))
		{
			ShowMultiLayerItemInfoForOneLayer item = new ShowMultiLayerItemInfoForOneLayer
			{
				TypeText = item2.Key,
				InfoList = item2.ToList()
			};
			resultList.Add(item);
		}
	}
public void OnResetFilterSort()
	{
		SortType = DefaultSortType;
		Services.SetSortLabel(GetEnumKey(SortType));
	}
public static PropFilterType PropTypeToPropFilterType(ProfessionPropertyType type)
	{
		switch (type)
		{
		case ProfessionPropertyType.Attack:
		case ProfessionPropertyType.BaseAttack:
		case ProfessionPropertyType.BaseAttackPercent:
			return PropFilterType.Attack;
		case ProfessionPropertyType.Defence:
		case ProfessionPropertyType.BaseDefence:
		case ProfessionPropertyType.BaseDefencePercent:
			return PropFilterType.Defence;
		case ProfessionPropertyType.MaxHp:
		case ProfessionPropertyType.BaseMaxHp:
		case ProfessionPropertyType.BaseMaxHpPercent:
			return PropFilterType.MaxHp;
		case ProfessionPropertyType.Speed:
		case ProfessionPropertyType.BaseSpeed:
		case ProfessionPropertyType.BaseSpeedPercent:
			return PropFilterType.Speed;
		case ProfessionPropertyType.KongFuMaster:
		case ProfessionPropertyType.BaseKongFuMaster:
			return PropFilterType.KongFuMaster;
		case ProfessionPropertyType.KongFuResistance:
		case ProfessionPropertyType.BaseKongFuResistance:
		case ProfessionPropertyType.KongFuResistancePercent:
			return PropFilterType.KongFuResistance;
		case ProfessionPropertyType.ElementMaster:
		case ProfessionPropertyType.BaseElementMaster:
		case ProfessionPropertyType.ElementMasterPercent:
			return PropFilterType.ElementMaster;
		case ProfessionPropertyType.ElementResistance:
		case ProfessionPropertyType.BaseElementResistance:
		case ProfessionPropertyType.ElementResistancePercent:
			return PropFilterType.ElementResistance;
		default:
		{
			UnityEngine.Debug.LogWarning("没有配置 "+type+" 到 PropFilterType 的转换！");
			return PropFilterType.Other;
		}
		}
	}
private string GetEnumKeyForTreasureCollect<T>(T eVal)
	{
		return GetEnumKeyAddSuffix(eVal, "_For_Treasure");
	}
private string GetEnumKeyAddSuffix<T>(T eVal, string suffix)
	{
		string enumKey = GetEnumKey(eVal);
		string text = enumKey + suffix;
		if (Services.ContainsLanguageKey(text))
		{
			return text;
		}
		return enumKey;
	}
private static string GetEnumKey(object obj)=>obj is ProfessionPropertyType?"PropType."+obj:$"{obj.GetType().Name}.{obj}";
}
}
