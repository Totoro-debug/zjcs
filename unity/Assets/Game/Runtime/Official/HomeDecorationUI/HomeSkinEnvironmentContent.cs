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

public class HomeSkinEnvironmentContent : HomeSkinContent<HomeEnvironmentType, HomeSkinEnvironmentSubTabItem>
{
	private SortedDictionary<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>> mSkinInfoDict = new SortedDictionary<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>>();

	protected override IComparer<HomeEnvironmentType> GetComparer()
	{
		return new HomeDecorationData.HomeEnvironmentTypeComparer(() => Services.EnvironmentSortOrder);
	}

	protected override void UpdateSkinItemData(SortedDictionary<HomeEnvironmentType, List<HomeSkinItemInfo>> dict, ItemInfo previewItem)
	{
		foreach (KeyValuePair<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>> item2 in mSkinInfoDict)
		{
			item2.Value.Clear();
		}
		foreach (KeyValuePair<HomeEnvironmentType, List<HomeSkinItemInfo>> item3 in dict)
		{
			item3.Value.Clear();
		}
		List<int> list = new List<int>();
		if (previewItem != null && Services.GetItemType(previewItem) == ItemType.HomeEnvironmentSkin)
		{
			list.Add(previewItem.ClassId);
		}
		mSkinInfoDict = HomeDecorationData.GetPlayerAllEnvironmentSkinInfo(Services, list);
		HomeEnvironmentType homeEnvironmentType = default;
		List<HomeEnvironmentSkinInfo> list2 = default;
		foreach (KeyValuePair<HomeEnvironmentType, List<HomeEnvironmentSkinInfo>> item4 in mSkinInfoDict)
		{
			item4.Deconstruct(out homeEnvironmentType, out list2);
			HomeEnvironmentType key = homeEnvironmentType;
			List<HomeEnvironmentSkinInfo> list3 = list2;
			list3.Sort((HomeEnvironmentSkinInfo a, HomeEnvironmentSkinInfo b) => a.Order.CompareTo(b.Order));
			if (!dict.TryGetValue(key, out var value))
			{
				value = new List<HomeSkinItemInfo>();
				dict.Add(key, value);
			}
			value.Clear();
			foreach (HomeEnvironmentSkinInfo item5 in list3)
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

	protected override int GetEquipItemId(HomeEnvironmentType environmentType)
	{
		return Services.GetCurEnvironmentSkinId(environmentType);
	}

	protected override void EquipItem(int itemId, Action onSuccess)
	{
		Services.EquipHomeEnvironment(itemId, onSuccess);
	}

	protected override bool TryGetFocusData(HomeEnvironmentType select, out Vector3 pos, out float viewSize, out float duration)
	{
		duration = ViewConfig.EnvironmentFocusDuration;
		if (ViewConfig.TryGetEnvironmentViewData(select, ViewDataType.Focus, out var viewData))
		{
			pos = viewData.Pos;
			viewSize = viewData.ViewSize;
			return true;
		}
		pos = Vector3.zero;
		viewSize = 0f;
		return false;
	}

	protected override HomeEnvironmentType GetItemSubType(int itemId)
	{
		return Services.EnvironmentParser.Get(itemId).Type;
	}
}

}
