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
public static class HomeDecorationData
{
	public abstract class HomeComparer<T> : IComparer<T> where T : Enum
	{
		protected abstract List<T> mSortOrder { get; }

		public int Compare(T x, T y)
		{
			int num = mSortOrder.IndexOf(x);
			if (num < 0)
			{
				num = Convert.ToInt32(x);
			}
			int num2 = mSortOrder.IndexOf(y);
			if (num2 < 0)
			{
				num2 = Convert.ToInt32(y);
			}
			return num.CompareTo(num2);
		}
	}

	public class EFurnitureComparer : HomeComparer<EFurniture>
	{
		private readonly Func<List<EFurniture>> read;
		public EFurnitureComparer(Func<List<EFurniture>> read) { this.read = read; }
		protected override List<EFurniture> mSortOrder => read();
	}

	public class HomeThemeTypeComparer : HomeComparer<HomeThemeType>
	{
		private readonly Func<List<HomeThemeType>> read;
		public HomeThemeTypeComparer(Func<List<HomeThemeType>> read) { this.read = read; }
		protected override List<HomeThemeType> mSortOrder => read();
	}

	public class HomeEnvironmentTypeComparer : HomeComparer<HomeEnvironmentType>
	{
		private readonly Func<List<HomeEnvironmentType>> read;
		public HomeEnvironmentTypeComparer(Func<List<HomeEnvironmentType>> read) { this.read = read; }
		protected override List<HomeEnvironmentType> mSortOrder => read();
	}

	public static SortedDictionary<HomeThemeType, List<HomeThemeSkinInfo>> GetPlayerAllHomeThemeSkinInfo(this IHomeDecorationContentServices player, IReadOnlyList<int> addClassIds = null)
	{
		SortedDictionary<HomeThemeType, List<HomeThemeSkinInfo>> sortedDictionary = new SortedDictionary<HomeThemeType, List<HomeThemeSkinInfo>>(new HomeThemeTypeComparer(() => player.ThemeSortOrder));
		ItemType type = ItemType.HomeThemeSkin;
		IHomeDecorationSkinParser<HomeThemeType> homeThemeSkinInfoParser = player.ThemeParser;
		HashSet<int> hashSet = (from item in player.FindItemsByItemType(type)
			select item.Info.ClassId).ToHashSet();
		if (addClassIds != null && addClassIds.Count > 0)
		{
			hashSet.UnionWith(addClassIds);
		}
		foreach (int item in hashSet)
		{
			HomeThemeSkinInfo homeThemeSkinInfo = homeThemeSkinInfoParser.Get(item);
			if (homeThemeSkinInfo != null)
			{
				if (!sortedDictionary.TryGetValue(homeThemeSkinInfo.Type, out var value))
				{
					value = new List<HomeThemeSkinInfo>();
					sortedDictionary.Add(homeThemeSkinInfo.Type, value);
				}
				if (!value.Contains(homeThemeSkinInfo))
				{
					value.Add(homeThemeSkinInfo);
				}
			}
		}
		HomeThemeType homeThemeType = default;
		List<HomeThemeSkinInfo> list = default;
		foreach (KeyValuePair<HomeThemeType, List<HomeThemeSkinInfo>> item2 in sortedDictionary)
		{
			item2.Deconstruct(out homeThemeType, out list);
			HomeThemeType themeType = homeThemeType;
			List<HomeThemeSkinInfo> list2 = list;
			HomeThemeSkinInfo defaultSkin = homeThemeSkinInfoParser.GetDefaultSkin(themeType);
			if (!list2.Contains(defaultSkin))
			{
				list2.Add(defaultSkin);
			}
			list2.Sort((HomeThemeSkinInfo a, HomeThemeSkinInfo b) => a.Order.CompareTo(b.Order));
		}
		return sortedDictionary;
	}

	public static SortedDictionary<EFurniture, List<FurnitureSkinInfo>> GetPlayerAllFurnitureSkinInfo(this IHomeDecorationContentServices player, IReadOnlyList<int> addClassIds = null)
	{
		SortedDictionary<EFurniture, List<FurnitureSkinInfo>> sortedDictionary = new SortedDictionary<EFurniture, List<FurnitureSkinInfo>>(new EFurnitureComparer(() => player.FurnitureSortOrder));
		ItemType type = ItemType.FurnitureSkin;
		IHomeDecorationSkinParser<EFurniture> furnitureSkinInfoParser = player.FurnitureParser;
		HashSet<int> hashSet = (from item in player.FindItemsByItemType(type)
			select item.Info.ClassId).ToHashSet();
		if (addClassIds != null && addClassIds.Count > 0)
		{
			hashSet.UnionWith(addClassIds);
		}
		foreach (int item in hashSet)
		{
			FurnitureSkinInfo furnitureSkinInfo = furnitureSkinInfoParser.Get(item);
			if (furnitureSkinInfo != null)
			{
				if (!sortedDictionary.TryGetValue(furnitureSkinInfo.Type, out var value))
				{
					value = new List<FurnitureSkinInfo>();
					sortedDictionary.Add(furnitureSkinInfo.Type, value);
				}
				if (!value.Contains(furnitureSkinInfo))
				{
					value.Add(furnitureSkinInfo);
				}
			}
		}
		EFurniture eFurniture = default;
		List<FurnitureSkinInfo> list = default;
		foreach (KeyValuePair<EFurniture, List<FurnitureSkinInfo>> item2 in sortedDictionary)
		{
			item2.Deconstruct(out eFurniture, out list);
			EFurniture furnitureType = eFurniture;
			List<FurnitureSkinInfo> list2 = list;
			FurnitureSkinInfo defaultSkin = furnitureSkinInfoParser.GetDefaultSkin(furnitureType);
			if (!list2.Contains(defaultSkin))
			{
				list2.Add(defaultSkin);
			}
			list2.Sort((FurnitureSkinInfo a, FurnitureSkinInfo b) => a.Order.CompareTo(b.Order));
		}
		return sortedDictionary;
	}

	public static SortedDictionary<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>> GetPlayerAllEnvironmentSkinInfo(this IHomeDecorationContentServices player, IReadOnlyList<int> addClassIds = null)
	{
		SortedDictionary<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>> sortedDictionary = new SortedDictionary<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>>(new HomeEnvironmentTypeComparer(() => player.EnvironmentSortOrder));
		ItemType type = ItemType.HomeEnvironmentSkin;
		IHomeDecorationSkinParser<HomeEnvironmentType> homeEnvironmentSkinInfoParser = player.EnvironmentParser;
		HashSet<int> hashSet = (from item in player.FindItemsByItemType(type)
			select item.Info.ClassId).ToHashSet();
		if (addClassIds != null && addClassIds.Count > 0)
		{
			hashSet.UnionWith(addClassIds);
		}
		foreach (int item in hashSet)
		{
			HomeEnvironmentSkinInfo homeEnvironmentSkinInfo = homeEnvironmentSkinInfoParser.Get(item);
			if (homeEnvironmentSkinInfo != null)
			{
				if (!sortedDictionary.TryGetValue(homeEnvironmentSkinInfo.Type, out var value))
				{
					value = new List<HomeEnvironmentSkinInfo>();
					sortedDictionary.Add(homeEnvironmentSkinInfo.Type, value);
				}
				if (!value.Contains(homeEnvironmentSkinInfo))
				{
					value.Add(homeEnvironmentSkinInfo);
				}
			}
		}
		HomeEnvironmentType homeEnvironmentType = default;
		List<HomeEnvironmentSkinInfo> list = default;
		foreach (KeyValuePair<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>> item2 in sortedDictionary)
		{
			item2.Deconstruct(out homeEnvironmentType, out list);
			HomeEnvironmentType environmentType = homeEnvironmentType;
			List<HomeEnvironmentSkinInfo> list2 = list;
			HomeEnvironmentSkinInfo defaultSkin = homeEnvironmentSkinInfoParser.GetDefaultSkin(environmentType);
			if (!list2.Contains(defaultSkin))
			{
				list2.Add(defaultSkin);
			}
			list2.Sort((HomeEnvironmentSkinInfo a, HomeEnvironmentSkinInfo b) => a.Order.CompareTo(b.Order));
		}
		return sortedDictionary;
	}
}
}
