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

public class HomeSkinThemeContent : HomeSkinContent<HomeThemeType, HomeSkinThemeSubTabItem>
{
	private SortedDictionary<HomeThemeType, List<HomeThemeSkinInfo>> mSkinInfoDict = new SortedDictionary<HomeThemeType, List<HomeThemeSkinInfo>>();

	protected override IComparer<HomeThemeType> GetComparer()
	{
		return new HomeDecorationData.HomeThemeTypeComparer(() => Services.ThemeSortOrder);
	}

	protected override void UpdateSkinItemData(SortedDictionary<HomeThemeType, List<HomeSkinItemInfo>> dict, ItemInfo previewItem)
	{
		foreach (KeyValuePair<HomeThemeType, List<HomeThemeSkinInfo>> item2 in mSkinInfoDict)
		{
			item2.Value.Clear();
		}
		foreach (KeyValuePair<HomeThemeType, List<HomeSkinItemInfo>> item3 in dict)
		{
			item3.Value.Clear();
		}
		List<int> list = new List<int>();
		if (previewItem != null && Services.GetItemType(previewItem) == ItemType.HomeThemeSkin)
		{
			list.Add(previewItem.ClassId);
		}
		mSkinInfoDict = HomeDecorationData.GetPlayerAllHomeThemeSkinInfo(Services, list);
		HomeThemeType homeThemeType = default;
		List<HomeThemeSkinInfo> list2 = default;
		foreach (KeyValuePair<HomeThemeType, List<HomeThemeSkinInfo>> item4 in mSkinInfoDict)
		{
			item4.Deconstruct(out homeThemeType, out list2);
			HomeThemeType key = homeThemeType;
			List<HomeThemeSkinInfo> list3 = list2;
			list3.Sort((HomeThemeSkinInfo a, HomeThemeSkinInfo b) => a.Order.CompareTo(b.Order));
			if (!dict.TryGetValue(key, out var value))
			{
				value = new List<HomeSkinItemInfo>();
				dict.Add(key, value);
			}
			value.Clear();
			foreach (HomeThemeSkinInfo item5 in list3)
			{
				HomeSkinItemInfo item = new HomeSkinItemInfo
				{
					ItemInfo = item5.ItemInfo,
					IsPreview = (item5.ItemInfo == previewItem)
				};
				value.Add(item);
			}
		}
	}

	protected override int GetEquipItemId(HomeThemeType themeType)
	{
		return Services.GetCurHomeThemeSkinId(themeType);
	}

	protected override void EquipItem(int itemId, Action onSuccess)
	{
		Services.EquipHomeTheme(itemId, onSuccess);
	}

	protected override bool TryGetFocusData(HomeThemeType select, out Vector3 pos, out float viewSize, out float duration)
	{
		duration = ViewConfig.ThemeFocusDuration;
		if (ViewConfig.TryGetThemeViewData(select, ViewDataType.Focus, out var viewData))
		{
			pos = viewData.Pos;
			viewSize = viewData.ViewSize;
			return true;
		}
		pos = Vector3.zero;
		viewSize = 0f;
		return false;
	}

	protected override HomeThemeType GetItemSubType(int itemId)
	{
		return Services.ThemeParser.Get(itemId).Type;
	}
}

}
