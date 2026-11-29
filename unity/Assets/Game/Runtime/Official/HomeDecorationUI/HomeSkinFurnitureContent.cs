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

public class HomeSkinFurnitureContent : HomeSkinContent<EFurniture, HomeSkinFurnitureSubTabItem>
{
	private SortedDictionary<EFurniture, List<FurnitureSkinInfo>> mFurnitureSkinDict = new SortedDictionary<EFurniture, List<FurnitureSkinInfo>>();

	protected override IComparer<EFurniture> GetComparer()
	{
		return new HomeDecorationData.EFurnitureComparer(() => Services.FurnitureSortOrder);
	}

	protected override void UpdateSkinItemData(SortedDictionary<EFurniture, List<HomeSkinItemInfo>> dict, ItemInfo previewItem)
	{
		foreach (KeyValuePair<EFurniture, List<FurnitureSkinInfo>> item2 in mFurnitureSkinDict)
		{
			item2.Value.Clear();
		}
		foreach (KeyValuePair<EFurniture, List<HomeSkinItemInfo>> item3 in dict)
		{
			item3.Value.Clear();
		}
		List<int> list = new List<int>();
		if (previewItem != null && Services.GetItemType(previewItem) == ItemType.FurnitureSkin)
		{
			list.Add(previewItem.ClassId);
		}
		mFurnitureSkinDict = HomeDecorationData.GetPlayerAllFurnitureSkinInfo(Services, list);
		EFurniture eFurniture = default;
		List<FurnitureSkinInfo> list2 = default;
		foreach (KeyValuePair<EFurniture, List<FurnitureSkinInfo>> item4 in mFurnitureSkinDict)
		{
			item4.Deconstruct(out eFurniture, out list2);
			EFurniture key = eFurniture;
			List<FurnitureSkinInfo> list3 = list2;
			if (!dict.TryGetValue(key, out var value))
			{
				value = new List<HomeSkinItemInfo>();
				dict.Add(key, value);
			}
			value.Clear();
			foreach (FurnitureSkinInfo item5 in list3)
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

	protected override bool OnCanSelectSkinItem(HomeSkinItemInfo info)
	{
		FurnitureSkinInfo furnitureSkinInfo = Services.FurnitureParser.Get(info.ItemInfo.ClassId);
		if (furnitureSkinInfo.Type != EFurniture.None && !Services.HasFurniture(furnitureSkinInfo.Type))
		{
			Services.SystemMessage("ui_preview_furniture_skin_not_unlock");
			return false;
		}
		return base.OnCanSelectSkinItem(info);
	}

	protected override int GetEquipItemId(EFurniture furniture)
	{
		return Services.GetCurFurnitureSkinId(furniture);
	}

	protected override void EquipItem(int itemId, Action onSuccess)
	{
		Services.EquipFurnitureSkin(itemId, onSuccess);
	}

	protected override bool TryGetFocusData(EFurniture select, out Vector3 pos, out float viewSize, out float duration)
	{
		duration = ViewConfig.FurnitureFocusDuration;
		if (ViewConfig.TryGetFurnitureViewData(select, ViewDataType.Focus, out var furnitureViewData))
		{
			pos = furnitureViewData.Pos;
			viewSize = furnitureViewData.ViewSize;
			return true;
		}
		pos = Vector3.zero;
		viewSize = 0f;
		return false;
	}

	protected override EFurniture GetItemSubType(int itemId)
	{
		return Services.FurnitureParser.Get(itemId).Type;
	}
}

}
